"""Болезни в «Недугах»: заражение, симптомы, новый спасбросок каждое утро или раз в сутки.

Пока болезнь скрыта, она ни на что не влияет и лежит только в таблице afflictions. Первый видимый эффект открывает этап
«Симптомы»: герой видит «Болен», действуют штрафы (метка aff:N, turntables/marks.py). Дальше сайт только напоминает:
срок, утро, сутки. Решает и нажимает Мастер, выпавшее на 1к4, 1к6, 1к10 тоже вписывает он.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/afflictions_win.py.
"""
import json
import re

from flask import abort, g, request, url_for

from turntables import classes_data, diseases_data as D, poisons_data as PD, tracker as T, world_calendar as wcal
from turntables.combat_rules import to_int
from turntables.reference_texts import original

MINS = (1, 60, wcal.DAY)
SICK = re.compile(r"болезн", re.I)
PROOF = re.compile(r"иммунитет[^.;]*болезн|не болеет", re.I)
AB_FULL = {"str": "Сила", "dex": "Ловкость", "con": "Телосложение", "int": "Интеллект", "wis": "Мудрость", "cha": "Харизма"}
FROM_ILL = "Из-за болезни"          # что игрок видит в окне спасброска, когда симптомы уже есть


def install(a):
    app, get_db = a.app, a.get_db
    heroes, words, done, fail = a.aff_heroes, a.aff_words, a.aff_done, a.aff_fail

    # ---------------- какие болезни есть ----------------
    def own_ills(cid):
        return [dict(json.loads(r["data"] or "{}"), id=f"own-{r['id']}", own=r["id"], name=r["name"])
                for r in get_db().execute("SELECT * FROM affliction_own WHERE campaign_id = ? AND kind = 'ill' ORDER BY name", (cid,))]

    def all_ills(cid):
        return own_ills(cid) + D.ILLS

    def spec_of(cid, key):
        return D.BY_ID.get(key) or next((p for p in own_ills(cid) if p["id"] == key), None)

    def rule(x):
        """Правила болезни: из книги — свежие, своя — какой была при заражении (её могли переписать или удалить)."""
        return D.BY_ID.get(x["key"]) or x["d"].get("spec") or {"name": x["name"], "ab": "con", "dc": 10, "fx": [], "unit": 2}

    a.ill_spec, a.ill_rule = spec_of, rule

    # ---------------- кто не болеет ----------------
    def proof(ch, p=None):
        """Почему болезнь героя не возьмёт — или ''."""
        calc = ch["calc"] or {}
        kin = [r for r in (calc.get("race"), calc.get("subrace")) if isinstance(r, dict)]
        if p and p.get("not") and any(p["not"] in str(r.get("id") or "") for r in kin):
            return kin[0].get("name", "")
        own = next((t[0] for r in kin for t in r.get("traits") or [] if len(t) > 1 and PROOF.search(original(str(t[1])))), "")
        if own:
            return own
        if any(SICK.search(str(line)) for line in (calc.get("fx") or {}).get("immune") or []):
            cls, sub = calc.get("cls"), calc.get("subclass")
            feats = classes_data.features_up_to(cls.get("id") if isinstance(cls, dict) else cls, sub.get("id") if isinstance(sub, dict) else sub, calc.get("level") or 1) if cls else []
            return next((f[1] for f in feats if PROOF.search(original(str(f[2])))), "иммунитет к болезням")
        return ""

    a.ill_proof = proof

    def against(p, ab):
        """Для a.aff_people: своё преимущество против болезней и кто не болеет."""
        def more(ch):
            chk = a.check_lookup(ch, f"sv:{ab}") or {}
            adv = [n.split(":")[0] if ":" in n else n for n in chk.get("notes") or [] if SICK.search(n) and "преимуществ" in n.lower()]
            no = proof(ch, p)
            return {"adv": adv, "immune": f"не болеет: {no}" if no else ""}
        return more

    a.ill_against = against

    def rested(xs, ab):
        """То же для болезней, которые уже есть (xs), — с преимуществом от «Восстановления» в простое."""
        more, of = against(None, ab), {x["chid"]: x for x in xs}

        def add(ch):
            m = more(ch)
            return dict(m, adv=m["adv"] + a.rest_adv(of[ch["id"]]))
        return add

    # ---------------- что болезнь делает ----------------
    def acting(x):
        """Что поставить на героя сейчас (a.aff_lay)."""
        d, rf, fx = x["d"], [], {"conds": []}
        for e in d.get("fx") or []:
            k, _ = D.split(e)
            if k == "exh":
                fx["noexh"] = 1
            elif k in ("hdh", "nohd"):
                fx["hdh"] = 1 if k == "hdh" else 2
            elif k == "nohp":
                fx["nohp"] = 1
            elif k == "eyes":
                n = d.get("eyes") or 1
                if n >= 5:
                    fx["conds"].append("blinded")
                else:
                    fx["pl"] = f"atk:-{n} sk:perception:-{n}"
            elif k.startswith("cond:"):
                fx["conds"].append(k[5:])
            elif k == "dis-atk":
                rf.append("dis:atk")
            elif k == "dis-ab":
                rf.append("dis:ab:*")
            elif k == "slow":
                fx["spd"] = "half"
        if d.get("mhp"):
            fx["mhp"] = -d["mhp"]
        return dict(fx, rf=" ".join(rf))

    def lines(x, st=None):
        """Что герой уже чувствует — строки для карточки и листа."""
        d, out = x["d"], []
        for e in d.get("fx") or []:
            k, _ = D.split(e)
            if k == "eyes":
                n = d.get("eyes") or 1
                out.append("Слепота" if n >= 5 else f"Всё плывёт: −{n} к атакам и Внимательности")
            elif k == "exh":
                n = st["exhaustion"] if st else 0
                out.append(f"Истощение {n}, само не проходит" if n else D.EFFECTS["exh"][2])
            elif k != "mhp":
                out.append(D.EFFECTS[k][2])
        if d.get("mhp"):
            out.append(f"Максимум хитов меньше на {d['mhp']}")
        return out

    # ---------------- описание вида для окна «Недуги» ----------------
    def tag(x, ch):
        if x["stage"] == "hidden":
            return "скрыто", "secret"
        if x["stage"] == "cured":
            return "вылечено", "good"
        if x["stage"] == "shown":
            return ("видно только герою" if x["d"].get("vis") == "hero" else "видны симптомы"), "seen"
        return a.aff_who_knows(x), "seen"

    def dc_now(x, p):
        return x["d"].get("dc") or p.get("again_dc")

    def next_text(x, p):
        if x["stage"] == "hidden":
            if x["due"] is None:
                return "симптомы покажете сами"
            t = a.aff_wtime(x["cid"])
            left = x["due"] - t if t is not None else 0
            return f"симптомы {a.aff_when(x['cid'], x['due'])}" + (f", через {wcal.span_text(left)}" if left > 0 else ", уже пора")
        dc = dc_now(x, p)
        if p.get("again") == "rest":
            return f"спасбросок после долгого отдыха, Сл {dc}" if dc else "после долгого отдыха станет хуже"
        if p.get("again") == "day":
            at = f"{a.aff_when(x['cid'], x['due'])}" if x["due"] is not None else "раз в сутки"
            return f"{at}: спасбросок, Сл {dc}" if dc else f"{at}: {D.outcome(p, 'bad')}"
        return "держится до лечения"

    def card(x, ch, st):
        p, d = rule(x), x["d"]
        facts = [("Дальше", next_text(x, p), "")]
        if x["stage"] == "hidden":
            facts.append(("Игрок видит", "ничего", "none"))
        else:
            facts.append(("Игрок видит", "«Болен», название скрыто" if x["stage"] == "shown" else "то, что вы рассказали", ""))
            now = lines(x, st)
            if now:
                facts.append(("Действует", ", ".join(map(D.lower, now)), ""))
        if d.get("fails"):
            facts.append(("Провалов", f"{d['fails']} из 3", ""))
        facts.append(("Вылечить может", p.get("heal") or D.LIGHT, ""))
        if d.get("src"):
            facts.append(("Откуда", d["src"], ""))
        acts, warn, t = [], "", a.aff_wtime(x["cid"])
        if x["stage"] == "hidden":
            acts += [{"label": "Показать симптомы сейчас", "go": f"show:{x['id']}", "main": x["due"] is not None and t is not None and x["due"] <= t},
                     {"label": "Сдвинуть срок", "go": f"due:{x['id']}"}, {"label": "Раскрыть", "go": f"reveal:{x['id']}"}]
        else:
            if x["stage"] == "shown":
                acts.append({"label": "Раскрыть болезнь", "go": f"reveal:{x['id']}", "main": True})
            if p.get("again_dc"):
                acts.append({"label": "Спасбросок сейчас", "url": url_for("ill_day", cid=x["cid"]), "fields": {"ids": str(x["id"])}})
            elif p.get("again"):
                acts.append({"label": "Стало хуже", "go": f"worse:{x['id']}"})
            if "laugh" in (d.get("fx") or []):
                acts.append({"label": "Приступ", "url": url_for("ill_fit", aid=x["id"])})
            if x["stage"] == "known":
                acts.append({"label": "Изменить рассказ", "go": f"reveal:{x['id']}"})
            top = a.char_ctx(ch).hp_max
            if st["exhaustion"] >= 6:
                warn = "Истощение 6: по книге это смерть."
            elif d.get("mhp") and top and d["mhp"] >= top:
                warn = "Максимум хитов дошёл до нуля: по книге это смерть."
        acts.append({"label": "Вылечить", "go": f"cure:aff:{x['id']}"})
        return {"facts": facts, "acts": acts, "warn": warn}

    def told(x):
        p = rule(x)
        what = lines(x) if x["d"].get("fx") else []
        what = what or [D.EFFECTS[D.split(e)[0]][2] for e in p.get("fx") or []]
        more = {"rest": "после отдыха станет лучше или хуже" if p.get("again_dc") else "после каждого отдыха хуже",
                "day": "раз в сутки становится лучше или хуже" if p.get("again_dc") else "с каждым днём хуже"}.get(p.get("again"), "")
        text = "; ".join([D.lower(t) for t in what] + ([more] if more else []))
        return [("name", "Название", x["name"], True), ("does", "Что она делает", D.upper(text), True),
                ("cure", "Чем лечится", p.get("heal") or D.LIGHT, True), ("dc", "Сложность", f"Сл {dc_now(x, p) or p['dc']}", False)]

    def sheet(x, ch, eye):
        out = {"title": "Болен", "note": "чем, пока неизвестно", "text": "", "lines": []}
        if eye["own"]:                  # самочувствие и числа — дело хозяина, другие видят только «Болен»
            out.update(text=x["d"].get("text", ""), lines=[("", t) for t in lines(x, a.load_char_state(ch["id"]))])
        if eye["told"]:
            t = a.aff_told(x)
            out.update(title=t["name"], text=t["words"] or out["text"], lines=out["lines"] + [ln for ln in t["lines"] if not eye["own"] or ln[0] != "Что она делает"])
            if t["name"] != "Болен":
                out["note"] = ""
        return out

    def unblock(x, st, ctx):
        """Болезнь больше не мешает восстанавливать хиты, остальное в силе («Восстановление» в простое)."""
        fx = x["d"].get("fx") or []
        x["d"]["fx"] = [e for e in fx if D.split(e)[0] not in D.NO_HEAL] + (["dry"] if "water" in fx else [])
        a.aff_lay(x, st, ctx, acting(x), [])

    a.AFF_KINDS["ill"] = {
        "icon": "u-ill", "gone": "Болезнь прошла", "log": "болезнь прошла", "public": "Болен", "unnamed": "Болен", "back": "Вернуть болезнь",
        "steps": ["Заражение", "Симптомы", "Раскрыта", "Прошла"], "reveal": ("раскрыть болезнь", "болезнь"), "due_text": "Когда покажутся симптомы.",
        "label": lambda x: x["name"], "tag": tag, "card": card, "told": told, "sheet": sheet,
        "blocks": lambda x: any(D.split(e)[0] in D.NO_HEAL for e in x["d"].get("fx") or []), "unblock": unblock,
        "need": lambda x: 6 if rule(x).get("hard") and x["stage"] != "hidden" else 0,        # какого круга нужна магия (turntables/cures.py)
    }

    # ---------------- заразить ----------------
    def infect(cid, ch, p, snap, n=None, src=""):
        """Новая болезнь героя. n — выпавший срок; у болезней без срока симптомы открывает следующее окно."""
        t = a.aff_wtime(cid)
        due = t + n * MINS[p["unit"]] if p.get("delay") and n is not None and t is not None else None
        return a.aff_new(cid, ch["id"], "ill", p["id"], p["name"], "hidden", due, snap, src=src, spec={k: v for k, v in p.items() if k not in ("beast", "own")})

    a.ill_infect = infect

    def dice_word(p):
        return f"{p['delay']}, {D.UNIT_WORDS[p['unit']][2]}" if p.get("delay") else ""

    def options(cid):
        """Болезни для выбора и что написать под полем (static/afflictions.js, data-set)."""
        return [{"p": p, "set": {"save": f"{AB_FULL[p['ab']]}, Сл {p['dc']}.", "brief": D.brief(p), "dice": dice_word(p) or "Срока нет", "n": p["delay"] if p.get("delay", "").isdigit() else ""}}
                for p in all_ills(cid)]

    def view_ill(cid, what):
        """«Заразить»: «ill», «ill:болезнь» или «ill:болезнь|откуда|id,id» из подсказки."""
        key, src, ids = (what.split("|") + ["", ""])[:3]
        p = spec_of(cid, key) or D.ILLS[0]
        return {"tpl": "_aff_ill.html", "title": "Недуги", "ic": "u-ill", "ills": options(cid), "p": p, "src": src, "picked": {to_int(i) for i in ids.split(",") if i},
                "party": a.aff_people(cid, p["ab"], heroes(cid), against(p, p["ab"])), "tab": "ill", "pre": bool(what)}

    def infected(cid, p, chars, n, src, snap):
        """Записать болезнь и её строку в журнал Мастера → какое окно открыть дальше."""
        new = [infect(cid, ch, p, snap, n, src) for ch in chars]
        a.aff_log(cid, [], [f"🤒 {p['name']}: заражение — " + ", ".join(ch["name"] for ch in chars)], snap)
        if p.get("delay"):
            ripe(cid, a.aff_wtime(cid), snap)          # срок «0»: уже пора
        return f"show:{new[0]['id']}" if not p.get("delay") else "now"

    def bad_term(p, n):
        return f"Впишите срок: {p['delay']}." if p.get("delay") and (n is None or not 0 <= n <= 999) else ""

    @app.route("/campaign/<int:cid>/afflictions/infect", methods=["POST"])
    @a.admin_required
    def ill_infect(cid):
        a.get_campaign(cid)
        f = request.form
        p = spec_of(cid, f.get("ill"))
        if p is None:
            return fail("Выберите болезнь.")
        chosen = [ch for ch in heroes(cid) if str(ch["id"]) in f.getlist("hero")]
        if not chosen:
            return fail("Отметьте, кому грозит.")
        how, src, n = f.get("how"), words(f.get("src"), 120), to_int(f.get("n"))
        if how == "now" and bad_term(p, n):
            return fail(bad_term(p, n))
        for hid, _, h in a.gm_hint_rows(cid, "ill-hit"):                 # подсказка об укусе сделала своё дело
            if h["ch"] in [ch["id"] for ch in chosen] and h["ill"] in ("", p["id"]):
                a.gm_hint_close(hid)
        if how == "now":
            return done(cid, infected(cid, p, chosen, n, src, a.Snapshot()))
        show = [ch for ch in heroes(cid) if f.get("others") == "1" and ch not in chosen and ch["owner_id"]] if how != "self" else []
        people = a.aff_people(cid, p["ab"], chosen + show, against(p, p["ab"]))
        rid = a.aff_ask(cid, people, p["ab"], p["dc"], {"act": "infect", "key": p["id"], "name": p["name"], "src": src,
                                                        "im": [q["ch"]["id"] for q in people if q["immune"]]}, self_=how == "self", show=[ch["id"] for ch in show])
        return done(cid, f"save:{rid}")

    def infect_say(m, p):
        if p["ch"]["id"] in (m.get("im") or []):
            return "не болеет", "im"
        return ("обошлось", "ok") if p["ok"] else ("заражение", "bad")

    def caught(m, people):
        return [p["ch"] for p in people if not p["ok"] and not p["show"] and p["ch"]["id"] not in (m.get("im") or [])]

    def infect_form(cid, m, people):
        p = spec_of(cid, m["key"]) or D.ILLS[0]
        if not caught(m, people):
            return {"form_tpl": "", "yes": "Готово", "no": ""}
        return {"form_tpl": "_aff_ill_when.html", "p": p, "clock": a.aff_wtime(cid) is not None, "dice_word": dice_word(p), "yes": "Заразить", "no": "Не заражать"}

    def infect_apply(cid, m, people, f, snap):
        p, bad, n = spec_of(cid, m["key"]) or D.ILLS[0], caught(m, people), to_int(f.get("n"))
        if not bad:
            return "now", ""
        return bad_term(p, n) or (infected(cid, p, bad, n, m.get("src", ""), snap), "")

    a.AFF_ACTS["infect"] = {"title": lambda m: m["name"], "icon": "u-ill", "say": infect_say, "form": infect_form, "apply": infect_apply, "yes": "Заразить", "no": "Не заражать"}

    # ---------------- заразный удар существа ----------------
    def carrier(ref):
        """Что разносит существо: «Крысиная лихорадка». Мастеру в списке боя."""
        return (D.BY_ID.get(D.BEASTS.get((ref or "").removeprefix("srd:"))) or {}).get("name", "")

    def bite(cid, akey, sel, tkey, snap):
        """Существо попало ударом, в описании которого есть болезнь: полоса Мастеру. Игрок не узнаёт ничего."""
        i = (sel or "").removeprefix("src-monster=")
        if not akey.startswith("en:") or not tkey.startswith("pc:") or not i.isdigit() or not (sel or "").startswith("src-monster="):
            return
        acts = (a.actor_options(akey, cid) or {}).get("monster_actions") or []
        spec = PD.parse_hit_save(acts[int(i) - 1].get("hint"), acts[int(i) - 1].get("name")) if 0 < int(i) <= len(acts) else None
        if not spec or not spec.get("ill"):
            return
        r = get_db().execute("SELECT name, monster FROM combatants WHERE id = ?", (int(akey[3:]),)).fetchone()
        if r is None:
            return
        key, ch = D.BEASTS.get((r["monster"] or "").removeprefix("srd:"), ""), a.aff_hero(cid, int(tkey[3:]))
        p = spec_of(cid, key) if key else None
        if ch is None or p and (a.ill_proof(ch, p) or any(x["key"] == key for x in a.aff_rows(cid, chid=ch["id"], kind="ill"))):
            return                              # не болеет вовсе или этой уже болен
        for hid, _, h in a.gm_hint_rows(cid, "ill-hit"):
            if h["ch"] == ch["id"] and h["ill"] == key:
                snap.row("gm_hints", hid)
                get_db().execute("UPDATE gm_hints SET data = ? WHERE id = ?", (json.dumps(dict(h, n=h.get("n", 1) + 1), ensure_ascii=False), hid))
                return
        a.gm_hint(cid, "ill-hit", {"ch": ch["id"], "ill": key, "src": r["name"], "n": 1}, snap)

    a.ill_carrier, a.ill_bite = carrier, bite

    # ---------------- симптомы ----------------
    def view_show(cid, what):
        x = a.aff_own(cid, what)
        ch, p = a.aff_hero(cid, x["chid"]) or abort(404), rule(x)
        fx = [{"id": e, "t": D.EFFECTS[D.split(e)[0]][0], "s": D.EFFECTS[D.split(e)[0]][1], "die": D.split(e)[1]} for e in p.get("fx") or []]
        return {"tpl": "_aff_ill_show.html", "title": f"{ch['name']}: симптомы", "ic": "u-ill", "x": x, "ch": ch, "fx": fx, "lead": x["name"] + ".",
                "feel": p.get("feel", ""), "tag": "Пока знаете только вы", "die": next((e["die"] for e in fx if e["die"]), "")}

    @app.route("/affliction/<int:aid>/symptoms", methods=["POST"])
    @a.admin_required
    def ill_show(aid):
        """«Показать симптомы»: что чувствует герой, какие штрафы начнутся, кто увидит «Болен»."""
        x = a.aff_get(aid) or abort(404)
        cid, f, p = x["cid"], request.form, rule(x)
        ch = a.aff_hero(cid, x["chid"])
        if x["kind"] != "ill" or x["stage"] != "hidden" or ch is None:
            return done(cid)
        picked = [e for e in p.get("fx") or [] if e in f.getlist("fx")]
        die, n = drop_die(picked), to_int(f.get("n"))
        if die and (n is None or not 0 < n <= 200):
            return fail(f"Впишите, на сколько меньше максимум хитов: {die}.")
        surface(x, ch, picked, n, words(f.get("feel"), 400), "all" if f.get("vis") == "all" else "hero", a.Snapshot())
        return done(cid, "now", "Симптомы показаны")

    def drop_die(fx):
        """Кость, на которую падает максимум хитов, если среди симптомов он есть."""
        return next((D.split(e)[1] for e in fx if D.split(e)[0] == "mhp"), "")

    def surface(x, ch, picked, n, feel, vis, snap):
        """Симптомы вышли наружу: штрафы начались, игроку — карточка."""
        cid, p = x["cid"], rule(x)
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        x["d"].update(fx=picked, text=feel, vis=vis)
        if drop_die(picked):
            x["d"]["mhp"] = n
        if "exh" in picked:
            st["exhaustion"] = min(6, st["exhaustion"] + 1)
        t = a.aff_wtime(cid)
        x["due"] = t + wcal.DAY if p.get("again") == "day" and t is not None else None
        a.aff_put(x, snap, "shown")
        a.aff_lay(x, st, ctx, acting(x), [])
        save()
        a.hero_notice(cid, ch, "Вам нездоровится", x["d"]["text"], [("Болен", "чем, пока неизвестно")] + [("", t) for t in lines(x, st)], icon="ill", snap=snap)
        a.aff_log(cid, [] if x["d"]["vis"] == "hero" else [f"🤒 {name}: нездоровится"], [f"🤒 {name}: симптомы — {x['name']}"], snap)

    def ripe(cid, now, snap):
        """Настройка «Симптомы: сами, как выйдет срок»: показать всё, чему пора. Где нужна кость, по-прежнему спросит полоса."""
        if now is None or a.aff_knob(cid, "af_due") != "self":
            return
        for x in a.aff_rows(cid, ("hidden",), kind="ill"):
            ch, p = a.aff_hero(cid, x["chid"]), rule(x)
            if ch is not None and x["due"] is not None and x["due"] <= now and not drop_die(p.get("fx") or []):
                snap.row("afflictions", x["id"])
                surface(x, ch, list(p.get("fx") or []), None, p.get("feel", ""), "all", snap)

    a.AFF_CLOCK.append(lambda cid, old, new: ripe(cid, new, g.get("clock_snap") or a.Snapshot()))

    # ---------------- новый спасбросок: утро и сутки ----------------
    def mine(cid, ids):
        out = [a.aff_get(i) for i in ids if i]
        return [x for x in out if x and x["cid"] == cid and x["kind"] == "ill" and x["stage"] in ("shown", "known")]

    def passed(x, p):
        """Этот раз отработан: утро снято, сутки сдвинуты на следующие."""
        x["d"].pop("pend", None)
        x["d"].pop("eased", None)
        t = a.aff_wtime(x["cid"])
        if p.get("again") == "day" and x["due"] is not None and t is not None and x["due"] <= t:
            x["due"] += wcal.DAY

    def skip(cid, ids, snap):
        for x in mine(cid, ids):
            snap.row("afflictions", x["id"])
            passed(x, rule(x))
            a.aff_put(x)

    @app.route("/campaign/<int:cid>/afflictions/day", methods=["POST"])
    @a.admin_required
    def ill_day(cid):
        """Новый спасбросок от болезни: do=self — впишет Мастер, skip — в этот раз без него, иначе — окно игроку."""
        a.get_campaign(cid)
        f = request.form
        xs = mine(cid, [to_int(i) for i in (f.get("ids") or "").split(",")])
        if xs and f.get("do") == "skip":
            skip(cid, [x["id"] for x in xs], a.Snapshot())
        elif xs:
            p, dc = rule(xs[0]), dc_now(xs[0], rule(xs[0]))
            people = a.aff_people(cid, p["ab"], [c for c in (a.aff_hero(cid, x["chid"]) for x in xs) if c], rested(xs, p["ab"]))
            if dc and people:
                rid = a.aff_ask(cid, people, p["ab"], dc, {"act": "day", "ids": {str(x["chid"]): x["id"] for x in xs}, "name": xs[0]["name"]}, note=FROM_ILL, self_=f.get("do") == "self")
                return done(cid, f"save:{rid}")
        return done(cid)

    def day_rows(m, people):
        for q in people:
            x = a.aff_get((m.get("ids") or {}).get(str(q["ch"]["id"])) or 0)
            if x and x["stage"] in ("shown", "known"):
                yield q, x, rule(x)

    def dice_of(p, ok):
        """Что вписать Мастеру: 1к10 при провале у пса смерти, 1к6 при успехе у хохочущей лихорадки."""
        code = p.get("good" if ok else "bad") or ""
        return code.split(":", 1)[1] if code.startswith("mhp") else code[3:] if code.startswith("dc-") else ""

    def day_form(cid, m, people):
        rows, p = [], {}
        for q, x, p in day_rows(m, people):
            die = dice_of(p, q["ok"])
            if die:
                rows.append({"ch": q["ch"], "die": die, "t": ("сложность меньше на " if q["ok"] else "максимум хитов меньше на ") + die})
        return {"form_tpl": "_aff_ill_day.html", "rows": rows, "note": [("Провал", D.outcome(p, "bad") + "."), ("Успех", D.outcome(p, "good") + ".")] if p else []}

    def step(x, p, ok, n, st, ctx, snap, pub, gm, name):
        """Провал или успех нового спасброска. n — выпавшее на кости, если она нужна."""
        d, code, ch = x["d"], p.get("good" if ok else "bad") or "", a.aff_hero(x["cid"], x["chid"])
        said, well = "", False
        gm.append(f"{name}: {x['name']}, " + (("успех — " if ok else "провал — ") if p.get("again_dc") else "") + D.outcome(p, "good" if ok else "bad"))
        if code in ("exh+1", "exh-1"):
            st["exhaustion"] = max(0, min(6, st["exhaustion"] + (1 if code == "exh+1" else -1)))
            well, said = code == "exh-1" and st["exhaustion"] == 0, f"Истощение {st['exhaustion']}"
        elif code.startswith("mhp"):
            d["mhp"] = (d.get("mhp") or 0) + (n or 0)
            said = f"Максимум хитов меньше на {d['mhp']}"
        elif code == "eyes+1":
            d["eyes"] = min(5, (d.get("eyes") or 1) + 1)
            said = "Слепота" if d["eyes"] >= 5 else f"Всё плывёт: −{d['eyes']} к атакам и Внимательности"
        elif code.startswith("dc-"):
            d["dc"] = max(0, dc_now(x, p) - (n or 0))
            well = d["dc"] <= 0
            gm.append(f"{name}: {x['name']}, сложность теперь {d['dc']}")
        elif code.startswith("mad"):
            d["fails"] = (d.get("fails") or 0) + 1
            if d["fails"] == 3:
                a.gm_hint(x["cid"], "ill-mad", {"ch": x["chid"], "name": name, "ill": x["name"]}, snap)
        elif code == "well":
            well = True
        elif code.startswith("wells"):
            d["wins"] = (d.get("wins") or 0) + 1
            well = d["wins"] >= int(code[6:] or 3)
        snap.row("afflictions", x["id"])
        passed(x, p)
        if well:
            a.aff_cure(x, st, snap, "тело справилось само")
            left = [("Осталось", f"истощение {st['exhaustion']}, теперь проходит за долгий отдых")] if st["exhaustion"] else []
            a.hero_notice(x["cid"], ch, "Болезнь прошла", "", left, icon="ill", tone="good", snap=snap)
            (gm if d.get("vis") == "hero" else pub).append(f"✨ {name}: болезнь прошла")
            return
        a.aff_put(x)
        a.aff_lay(x, st, ctx, acting(x), [])
        if said:
            a.hero_notice(x["cid"], ch, "Сегодня легче" if ok else "Вам хуже", "", [("", said)], icon="ill", tone="good" if ok else "", snap=snap)

    def day_apply(cid, m, people, f, snap):
        todo = list(day_rows(m, people))
        got = {q["ch"]["id"]: to_int(f.get(f"n{q['ch']['id']}")) for q, _, _ in todo}
        for q, x, p in todo:
            die, n = dice_of(p, q["ok"]), got[q["ch"]["id"]]
            if die and (n is None or not 0 < n <= 200):
                return f"{q['ch']['name']}: впишите выпавшее на {die}."
        pub, gm = [], []
        for q, x, p in todo:
            st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
            step(x, p, q["ok"], got[q["ch"]["id"]], st, ctx, snap, pub, gm, name)
            save()
        a.aff_log(cid, pub, gm, snap)
        return "now", ""

    a.AFF_ACTS["day"] = {"title": lambda m: m["name"], "icon": "u-ill", "say": lambda m, p: ("легче", "ok") if p["ok"] else ("хуже", "bad"),
                         "form": day_form, "apply": day_apply, "skip": lambda cid, m, snap: skip(cid, (m.get("ids") or {}).values(), snap),
                         "yes": "Применить", "no": "Оставить как было"}

    def view_worse(cid, what):
        x = a.aff_own(cid, what)
        ch, p = a.aff_hero(cid, x["chid"]) or abort(404), rule(x)
        return {"tpl": "_aff_ill_worse.html", "title": f"{ch['name']}: болезнь берёт своё", "ic": "u-ill", "x": x, "die": dice_of(p, False),
                "lead": f"{x['name']}. {D.upper(D.outcome(p, 'bad'))}.", "salve": x["key"] == "sight-rot"}

    @app.route("/affliction/<int:aid>/worse", methods=["POST"])
    @a.admin_required
    def ill_worse(aid):
        """Болезнь без нового спасброска: стало хуже само; do=skip — в этот раз обошлось (помогла мазь)."""
        x = a.aff_get(aid) or abort(404)
        cid, snap, n = x["cid"], a.Snapshot(), to_int(request.form.get("n"))
        if not mine(cid, [aid]):
            return done(cid)
        if request.form.get("do") == "skip":
            skip(cid, [aid], snap)
            return done(cid)
        die = dice_of(rule(x), False)
        if die and (n is None or not 0 < n <= 200):
            return fail(f"Впишите выпавшее на {die}.")
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        pub, gm = [], []
        step(x, rule(x), False, n, st, ctx, snap, pub, gm, name)
        save()
        a.aff_log(cid, pub, gm, snap)
        return done(cid)

    # ---------------- приступ хохочущей лихорадки ----------------
    @app.route("/affliction/<int:aid>/fit", methods=["POST"])
    @a.admin_required
    def ill_fit(aid):
        x = a.aff_get(aid) or abort(404)
        ch = a.aff_hero(x["cid"], x["chid"])
        if not mine(x["cid"], [aid]) or ch is None:
            return done(x["cid"])
        rid = a.aff_ask(x["cid"], a.aff_people(x["cid"], "con", [ch], rested([x], "con")), "con", 13, {"act": "fit", "aid": aid, "name": x["name"]}, note=FROM_ILL)
        return done(x["cid"], f"save:{rid}")

    def fit_form(cid, m, people):
        return {"form_tpl": "", "yes": "Готово", "no": ""} if people[0]["ok"] else {"form_tpl": "_aff_ill_fit.html"}

    def fit_apply(cid, m, people, f, snap):
        x, n = a.aff_get(m["aid"]), to_int(f.get("n"))
        if not x or people[0]["ok"]:
            return "now", ""
        if n is None or not 1 <= n <= 10:
            return "Впишите урон: 1к10."
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        notes = []
        T.damage(st, ctx, n, notes)
        T.add_condition(st, ctx, "incapacitated", 10, None, notes)
        save()
        a.hero_notice(cid, a.aff_hero(cid, x["chid"]), "Приступ смеха", "Вы хохочете и не можете остановиться.",
                      [(f"−{n} хитов", "психической энергией"), ("Минуту вы недееспособны", "в конце каждого хода новый спасбросок Телосложения")], icon="ill", snap=snap)
        a.aff_log(cid, [f"🤒 {name}: приступ смеха, −{n} хитов"], [f"{name}: {x['name']}, приступ. Кто начнёт ход в 10 футах, может заразиться: Телосложение, Сл 10"], snap)
        return "now", "Рядом могли заразиться: Телосложение, Сл 10"

    a.AFF_ACTS["fit"] = {"title": lambda m: f"{m['name']}: приступ", "icon": "u-ill", "say": lambda m, p: ("сдержит смех", "ok") if p["ok"] else ("приступ", "bad"),
                         "form": fit_form, "apply": fit_apply, "yes": "Начать приступ", "no": "Обошлось"}

    # ---------------- список и своя болезнь ----------------
    def list_ill(cid, _=""):
        return {"list_tpl": "_aff_ill_list.html", "ills": [{"p": p, "brief": D.brief(p), "save": f"{AB_FULL[p['ab']]}, Сл {p['dc']}"} for p in all_ills(cid)]}

    a.AFF_LISTS.append(("ill", "Болезни", list_ill))

    def view_own(cid, what):
        p = next((q for q in own_ills(cid) if str(q["own"]) == what), None)
        q = p or {"ab": "con", "dc": 12, "delay": "1к4", "unit": 2, "fx": ["exh"], "again": "rest", "bad": "exh+1", "good": "exh-1"}
        return {"tpl": "_aff_ill_own.html", "title": p["name"] if p else "Своя болезнь", "ic": "u-ill", "p": q, "own": p["own"] if p else None,
                "effects": [(e, *D.EFFECTS[e][:2]) for e in D.OWN_FX], "has": {D.split(e)[0]: D.split(e)[1] or "1" for e in q["fx"]},
                "abilities": list(AB_FULL.items()), "again": D.AGAIN, "bad": D.BAD, "good": D.GOOD, "bad_now": "mhp" if q["bad"].startswith("mhp") else q["bad"],
                "drop": next((D.split(e)[1] for e in [*q["fx"], q["bad"]] if e.startswith("mhp:")), "1к6"), "tag": "Видите только вы"}

    @app.route("/campaign/<int:cid>/afflictions/ill", methods=["POST"])
    @a.admin_required
    def ill_own(cid):
        """Своя болезнь: сохранить, сохранить и заразить, удалить."""
        a.get_campaign(cid)
        f, db = request.form, get_db()
        oid = to_int(f.get("own"))
        if f.get("do") == "drop":
            db.execute("DELETE FROM affliction_own WHERE id = ? AND campaign_id = ? AND kind = 'ill'", (oid, cid))
            return done(cid, "list:ill", "Болезнь удалена")
        p = D.clean(dict(f.to_dict(), fx=f.getlist("fx")))
        if not p["name"]:
            return fail("Назовите болезнь.")
        if (f.get("delay") or "").strip() and not p["delay"]:
            return fail("Срок — число или кости: 2, 1к4, 1к6+1.")
        data = json.dumps(p, ensure_ascii=False)
        if not oid or not db.execute("UPDATE affliction_own SET name = ?, data = ? WHERE id = ? AND campaign_id = ? AND kind = 'ill'", (p["name"], data, oid, cid)).rowcount:
            oid = db.execute("INSERT INTO affliction_own (campaign_id, kind, name, data, created_at) VALUES (?, 'ill', ?, ?, ?)", (cid, p["name"], data, a.now())).lastrowid
        return done(cid, f"ill:own-{oid}" if f.get("do") == "infect" else "list:ill", "Болезнь сохранена")

    a.AFF_VIEWS.update({"ill": view_ill, "show": view_show, "worse": view_worse, "own-ill": view_own})
    a.AFF_TABS.append(("ill", "Заразить"))
    a.AFF_SCENE.append({"id": "ill", "name": "Болезни", "icon": "u-ill", "verb": "Заразить", "rows": lambda cid: [(p["id"], p["name"], f"{AB_FULL[p['ab']]}, Сл {p['dc']}") for p in all_ills(cid)]})

    # ---------------- напоминания полосой ----------------
    def strips(cid):
        t, out, again = a.aff_wtime(cid), [], {}
        busy = {i for s in a.aff_open_saves(cid) for i in (s["meta"]["aff"].get("ids") or {}).values()}
        for x in a.aff_rows(cid, kind="ill"):
            ch, p = a.aff_hero(cid, x["chid"]), rule(x)
            if ch is None or x["id"] in busy:
                continue
            late = x["due"] is not None and t is not None and x["due"] <= t
            if x["stage"] == "hidden":
                if late:
                    out.append({"icon": "ill", "title": f"{ch['name']}: пора симптомам", "text": f"{x['name']}. Игрок пока ничего не видит.",
                                "acts": [{"label": "Показать игроку", "main": True, "dialog": "aff-dialog", "open": f"show:{x['id']}"},
                                         {"label": "Сдвинуть срок", "dialog": "aff-dialog", "open": f"due:{x['id']}"}]})
            elif x["d"].get("pend") or p.get("again") == "day" and late:
                again.setdefault((x["key"], dc_now(x, p), p["again"]), []).append((x, ch, p))
        for (_, dc, kind), items in again.items():
            why, name = "утро после долгого отдыха" if kind == "rest" else "прошли сутки", items[0][0]["name"]
            if dc:
                ids, url = ",".join(str(x["id"]) for x, _, _ in items), url_for("ill_day", cid=cid)
                out.append({"icon": "ill", "title": ", ".join(ch["name"] for _, ch, _ in items) + ": спасбросок от болезни", "text": f"{name}, {why}. Сл {dc}.",
                            "acts": [{"label": "Попросить спасбросок", "main": True, "post": url, "fields": {"ids": ids}, "stay": True},
                                     {"label": "Впишу сам", "post": url, "fields": {"ids": ids, "do": "self"}},
                                     {"label": "Пропустить", "post": url, "fields": {"ids": ids, "do": "skip"}, "stay": True}]})
                continue
            for x, ch, p in items:
                out.append({"icon": "ill", "title": f"{ch['name']}: становится хуже", "text": f"{name}, {why}: {D.outcome(p, 'bad')}.",
                            "acts": [{"label": "Открыть", "main": True, "dialog": "aff-dialog", "open": f"worse:{x['id']}"}]})
        for hid, _, h in a.gm_hint_rows(cid, "ill-hit"):
            ch, p = a.aff_hero(cid, h["ch"]), spec_of(cid, h["ill"]) if h["ill"] else None
            if ch is None:
                continue
            say = f"{h['src']}. {p['name']}, Сл {p['dc']}" if p else f"{h['src']}: в описании удара есть болезнь"
            pick = {"label": "Впишу сам" if p else "Выбрать болезнь", "main": not p}
            pick.update({"post": url_for("ill_infect", cid=cid), "fields": {"ill": p["id"], "hero": ch["id"], "src": h["src"], "how": "self"}} if p
                        else {"dialog": "aff-dialog", "open": f"ill:|{h['src']}|{ch['id']}"})
            ask = [{"label": "Попросить спасбросок", "main": True, "post": url_for("ill_infect", cid=cid), "stay": True,
                    "fields": {"ill": p["id"], "hero": ch["id"], "src": h["src"], "how": "ask"}}] if p else []
            out.append({"icon": "ill", "title": f"{ch['name']}: возможно заражение", "text": say + (f", попаданий: {h['n']}" if h.get("n", 1) > 1 else "") + ".",
                        "acts": ask + [pick, {"label": "Не в этот раз", "url": url_for("gm_hint_dismiss", hid=hid)}]})
        for hid, _, h in a.gm_hint_rows(cid, "ill-mad"):
            out.append({"icon": "mad", "title": f"{h['name']}: третий провал", "text": f"{h['ill']}: по книге бессрочное безумие.",
                        "acts": ([{"label": "Свести с ума", "main": True, "dialog": "aff-dialog", "open": f"mad:forever|{h['ill']}|{h['ch']}"}] if "mad" in a.AFF_VIEWS else [])
                        + [{"label": "Не нужно", "url": url_for("gm_hint_dismiss", hid=hid)}]})
        return out

    a.AFF_STRIPS.append(strips)

    def morning(cid, chars, snap):
        """Кончился долгий отдых: болезни, которые проверяются по утрам, ждут спасброска."""
        ids = {ch["id"] for ch in chars}
        for x in a.aff_rows(cid, ("shown", "known"), kind="ill"):
            if x["chid"] in ids and rule(x).get("again") == "rest":
                snap.row("afflictions", x["id"])
                x["d"]["pend"] = 1
                a.aff_put(x)

    a.AFF_REST.append(morning)
