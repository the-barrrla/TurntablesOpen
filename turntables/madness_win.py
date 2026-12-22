"""Безумие в окне «Недуги» и полосы Мастера; «Ужас» в окне «Мастер просит бросок».

Вкладка «Свести с ума»: вид, кому, откуда, строка таблицы, свои слова и «Так увидит …». Кнопки — «Дать безумие» (строку выбрал
Мастер) и «Бросит игрок». Тем же окном Мастер вписывает к100 за игрока и меняет строку. «Решить» после «Не хочу это играть» —
перекинуть, другая строка, без безумия, оставить.

«Ужас» — спасбросок Харизмы с описанием от Мастера; игроки видят только «Ответ отправлен». Провал ведёт к таблице: сразу или
когда Мастер решит по итогам.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/madness.py.
"""
from flask import abort, redirect, request, url_for

from turntables import madness_data as MD
from turntables import world_calendar as wcal
from turntables.combat_rules import to_int
from turntables.madness import OVER, acting, forever, msg, quote, upper


def install(a):
    app, get_db = a.app, a.get_db
    done, fail, words, mad = a.aff_done, a.aff_fail, a.aff_words, a.mad

    # ---------------- карточка в «Кто чем болен» ----------------
    def tag(x, ch):
        if x["d"].get("no"):
            return "ждёт вашего решения", "secret"
        return ("видят все" if mad["loud"](x) else f"{ch['name']} знает, остальные нет", "seen") if ch["owner_id"] else ("игрока нет, знаете только вы", "secret")

    def subs(x):
        """Подписи под дорожкой «Началось → Длится → Прошло»."""
        t0, cid = (x["d"].get("at") or {}).get("shown"), x["cid"]
        out = {"shown": ", ".join(s for s in (a.aff_when(cid, t0).replace("сегодня, ", ""), f"выпало {x['d']['roll']}" if x["d"].get("roll") else "") if s)}
        if x["stage"] == "cured":
            return out
        if forever(x):
            return dict(out, last="без срока", cured="когда вылечат")
        if mad["left"](x):
            out["last"] = "ещё " + wcal.span_text(mad["left"](x))
        if x["due"] is not None:
            out["cured"] = a.aff_when(cid, x["due"]).replace("сегодня, ", "в ")
        return out

    def card(x, ch, st):
        d, hid = x["d"], not acting(x) or mad["hush"](x)
        does = "пока ничего" if d.get("no") else "отступило, пока держится «Умиротворение»" if d.get("calm") else d.get("does") or "чисел нет, это часть характера"
        facts = ([("В листе", quote(x), "")] if forever(x) and d.get("see") else []) + [
            ("Действует", does, "none" if d.get("no") else ""), ("Остальные видят", "ничего" if hid else quote(x) if mad["loud"](x) else "«Не в себе»", "none" if hid else "")]
        if d.get("src"):
            facts.append(("Откуда", d["src"], ""))
        facts.append(("Снимут", "«Высшее восстановление» или вы, в любой момент" if forever(x) else "«Малое восстановление» совсем, «Умиротворение» на время", ""))
        cure = {"label": "Вылечить", "go": f"cure:aff:{x['id']}"}
        if d.get("no"):
            return {"facts": facts, "warn": f"{ch['name']}: «Не хочу это играть». Строка не действует, пока вы не решите.",
                    "acts": [{"label": "Решить", "go": f"mad-no:{x['id']}", "main": True}, cure]}
        acts = [{"label": "Подать повод" if forever(x) else "Прислать видение", "icon": "u-eye", "main": True,
                 "msg": msg(ch, "voice" if "только одному" in x["name"] else "vision")}] if ch["owner_id"] else []
        return {"facts": facts, "acts": acts + [{"label": "Изменить слова" if forever(x) else "Сменить строку", "go": f"mad-row:{x['id']}"}, cure]}

    def cured(x, st):
        d = x["d"]
        how = d.get("how") or "Мастер"
        facts = [("Чем", "срок вышел" if how == "само" else how, ""), ("Игрок видит", f"«{OVER}»", "")] + ([("Откуда", d["src"], "")] if d.get("src") else [])
        again = {"label": "Продлить", "go": f"mad-more:{x['id']}"} if d.get("end") else {"label": "Вернуть безумие", "url": url_for("aff_back", aid=x["id"])}
        return {"facts": facts, "acts": [{"label": "Убрать в прошлые", "url": url_for("aff_past", aid=x["id"])}, again]}

    a.AFF_KINDS["mad"].update(tag=tag, subs=subs, card=card, cured=cured)

    # ---------------- «Свести с ума» ----------------
    def of_mad(aid, cid=None):
        x = a.aff_get(to_int(aid) or 0)
        return x if x and x["kind"] == "mad" and cid in (None, x["cid"]) else abort(404)

    def side(cid, kind):
        """Под «Так увидит …»: что узнают остальные и знает ли игрок срок."""
        if kind == "forever":
            return "Ляжет в лист, к «Слабостям». Остальные игроки её " + ("увидят." if a.aff_knob(cid, "af_quirk") == "all" else "не увидят.")
        return ({"all": "Остальные увидят то же.", "none": "Остальные ничего не узнают."}.get(a.aff_knob(cid, "af_saw"), "Остальные увидят только «Не в себе».")
                + (" Срок игрок знает." if kind == "short" or a.aff_knob(cid, "af_term") == "all" else " Срок игрок узнает, если бросит 1к10 сам."))

    def form_of(cid, kinds, kind, **kw):
        tables = {k: mad["rows"](k) for k in kinds}
        kw.setdefault("tables", tables)
        return {"tpl": "_aff_mad.html", "ic": "u-mad", "kind": kind, "kinds": [k for k in MD.KINDS if k[0] in kinds], "die": {k: mad["table"](k)["die"] for k in kinds}, "clock": a.aff_wtime(cid) is not None, "side": {k: side(cid, k) for k in kinds},
                "own": {k: mad["table"](k)["name"] for k in kinds if not mad["table"](k)["builtin"]}, "src": "", "chid": None, "hid": "", "n": None, "x": None, "picked": None, **kw}

    def view_mad(cid, what):
        """what — «вид|откуда|герой|просьба»: просьба — номер ожидания броска, его Мастер вписывает сам."""
        kind, src, chid, hid = (what.split("|") + ["", "", "", ""])[:4]
        r, h = a.gm_hint_take(to_int(hid) or 0, "madroll")
        if r is not None and r["campaign_id"] == cid:
            ch = a.aff_hero(cid, h["ch"])
            return form_of(cid, [h["kind"]], h["kind"], title=f"{ch['name'] if ch else ''}: {MD.NAMES[h['kind']].lower()}", src=h.get("src", ""), chid=h["ch"], hid=hid, n=h.get("n"),
                           party=[ch] if ch else [], lead="Впишите, что выпало, или выберите строку сами.")
        kind = kind if kind in MD.NAMES else "short"
        return form_of(cid, [k for k, _ in MD.KINDS], kind, title="Недуги", tab="mad", src=src, chid=to_int(chid), party=a.aff_heroes(cid))

    def view_row(cid, what):
        x = of_mad(what, cid)
        ch, rows = a.aff_hero(cid, x["chid"]) or abort(404), mad["rows"](x["key"])
        if not any(e["id"] == x["d"].get("row") and e["name"] == x["name"] for e in rows):          # свои слова или строка прежней таблицы
            rows = [dict(now_row(x), lo=0, hi=0)] + rows
        out = form_of(cid, [x["key"]], x["key"], title=f"{ch['name']}: " + ("изменить слова" if forever(x) else "сменить строку"), x=x, party=[ch], chid=ch["id"],
                      src=x["d"].get("src", ""), n=x["d"].get("n"), picked="now" if rows[0]["id"] == "now" else x["d"].get("row"))
        return dict(out, tables={x["key"]: rows})

    def now_row(x):
        d = x["d"]
        return {"id": "now", "name": x["name"], "see": d.get("see", ""), "how": d.get("how") or [], "does": d.get("does", ""), "fx": d.get("fx") or {}, "conds": d.get("conds") or [],
                "sp": d.get("sp", ""), "small": d.get("see", "") if forever(x) else d.get("does", "")}

    def read_row(f, kind, x=None):
        """Строка из формы, её название и слова: (строка, название, что видит герой) — или текст ошибки."""
        rid = f.get(f"row_{kind}")
        row = now_row(x) if x and rid == "now" else next((e for e in mad["rows"](kind) if e["id"] == rid), None)
        if row is None:
            return "Выберите строку."
        said = words(f.get(f"words_{kind}"), 300)
        if kind != "forever":
            return row, row["name"], said if f"words_{kind}" in f else row["see"]
        head, _, tail = said.strip(" «»").partition(". ") if said else (row["name"], "", row["see"])
        return row, (head.strip(" .«»") or row["name"])[:120], tail.strip(" «»")

    def read_dur(f, kind):
        n = to_int(f.get(f"dur_{kind}"))
        return n if kind == "forever" or n is not None and 1 <= n <= 10 else 0

    NO_DUR = "Впишите, что выпало на 1к10: от 1 до 10."

    @app.route("/campaign/<int:cid>/afflictions/madness", methods=["POST"])
    @a.admin_required
    def mad_post(cid):
        """Строка выбрана Мастером или «Бросит игрок»."""
        a.get_campaign(cid)
        f = request.form
        kind = f.get("kind") if f.get("kind") in MD.NAMES else "short"
        ch = a.aff_hero(cid, f.get("hero"))
        if ch is None:
            return fail("Выберите, кому.")
        src, snap = words(f.get("src"), 120), a.Snapshot()
        r, h = a.gm_hint_take(to_int(f.get("hid")) or 0, "madroll")
        if f.get("do") == "ask":
            if not ch["owner_id"]:
                return fail("У этого героя нет игрока: выберите строку сами.")
            mad["pend"](cid, ch, kind, src, snap)
            a.log_event(cid, f"🌀 {ch['name']}: {MD.NAMES[kind].lower()}, бросает игрок", kind="info", gm_only=True, undo=snap.dump())
            return done(cid, "now", "Окно у игрока")
        got, n = read_row(f, kind), read_dur(f, kind)
        if isinstance(got, str) or n == 0:
            return fail(got if isinstance(got, str) else NO_DUR)
        if r is not None:
            snap.row("gm_hints", r["id"])
            a.gm_hint_close(r["id"])
        mad["give"](cid, ch, kind, got[0], n, src, got[2], snap, to_int(f.get("d100")), name=got[1])
        more = next((i for i, _, y in a.gm_hint_rows(cid, "madroll") if y.get("self")), None) if r is not None else None
        return done(cid, f"mad:|||{more}" if more else "now", "Готово")

    @app.route("/affliction/<int:aid>/row", methods=["POST"])
    @a.admin_required
    def mad_row_post(aid):
        x = of_mad(aid)
        if x["stage"] != "shown":
            return done(x["cid"])
        got, n = read_row(request.form, x["key"], x), read_dur(request.form, x["key"])
        if isinstance(got, str) or n == 0:
            return fail(got if isinstance(got, str) else NO_DUR)
        mad["change"](x, got[0], n, got[2], got[1], a.Snapshot())
        return done(x["cid"], "now", "Готово")

    # ---------------- «Не хочу это играть»: решает Мастер ----------------
    def view_no(cid, what):
        x = of_mad(what, cid)
        ch = a.aff_hero(cid, x["chid"]) or abort(404)
        said = MD.NAMES[x["key"]] + (f", к100: {x['d']['roll']}" if x["d"].get("roll") else "")
        return {"tpl": "_aff_mad_no.html", "title": f"{ch['name']}: «Не хочу это играть»", "ic": "u-mad", "lead": f"{said}, «{x['name']}». Причину сайт не спрашивает.", "x": x, "ch": ch,
                "msg": msg(ch, "note") if ch["owner_id"] else None}

    @app.route("/affliction/<int:aid>/answer", methods=["POST"])
    @a.admin_required
    def mad_answer(aid):
        x, do = of_mad(aid), request.form.get("what")
        cid = x["cid"]
        if x["stage"] != "shown" or not x["d"].get("no"):
            return done(cid)
        if do == "row":
            return done(cid, f"mad-row:{aid}")
        snap, ch = a.Snapshot(), a.get_character(x["chid"])
        if do == "keep":
            st, ctx, save, *_ = a.subject_by_key(f"pc:{ch['id']}", cid, snap)
            x["d"].pop("no")
            mad["lay"](x, st, ctx)
            a.aff_put(x, snap)
            save()
            mad["show"](x, snap, ch, can_no=False)
            say = "строка остаётся"
        elif do == "again":
            a.aff_put(x, snap, "past")
            mad["pend"](cid, ch, x["key"], x["d"].get("src", ""), snap, n=x["d"].get("n"), redo=True, blind=not x["d"].get("told"))
            say = "игрок бросает ещё раз"
        elif do == "none":
            a.aff_put(x, snap, "past")
            a.hero_notice(cid, ch, "Этого не будет", "Мастер снял безумие. Остальные об этом не узнают.", icon="mad", tone="good", snap=snap)
            say = "безумия не будет"
        else:
            return fail("Выберите, что решаете.")
        a.log_event(cid, f"🌀 {ch['name']}: «{x['name']}» — {say}", kind="info", gm_only=True, undo=snap.dump())
        return done(cid, "now", upper(say))

    # ---------------- «Продлить» ----------------
    def view_more(cid, what):
        x = of_mad(what, cid)
        ch = a.aff_hero(cid, x["chid"]) or abort(404)
        return {"tpl": "_aff_mad_more.html", "title": f"{ch['name']}: продлить", "ic": "u-mad", "lead": f"«{x['name']}» начнётся снова.", "x": x, "unit": 0 if x["key"] == "short" else 1}

    @app.route("/affliction/<int:aid>/more", methods=["POST"])
    @a.admin_required
    def mad_more(aid):
        """Отпустило рано, пусть длится ещё."""
        x = of_mad(aid)
        cid, n, unit = x["cid"], to_int(request.form.get("n")), 60 if request.form.get("unit") == "1" else 1
        if n is None or not 1 <= n <= 999:
            return fail("Впишите, на сколько.")
        if x["stage"] != "cured":
            return done(cid)
        snap, mins, t = a.Snapshot().row("afflictions", aid), n * unit, a.aff_wtime(cid)
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        for k in ("back", "how", "end", "rounds"):
            x["d"].pop(k, None)
        x["d"].get("at", {}).pop("cured", None)
        x["d"]["mins"], x["due"], x["stage"] = mins, t + mins if t is not None else None, "shown"
        mad["lay"](x, st, ctx, mins)
        a.aff_put(x)
        save()
        for hid, _, h in a.gm_hint_rows(cid, "mad-over"):
            if h.get("aff") == aid:
                snap.row("gm_hints", hid)
                a.gm_hint_close(hid)
        a.hero_notice(cid, a.get_character(x["chid"]), x["name"], "Ещё не всё: оно вернулось.", [("", s) for s in mad["lines"](x, mins)], icon="mad", tone="mad", snap=snap, more={"aff": aid})
        a.aff_log(cid, [] if mad["hush"](x) else [f"🌀 {name}: снова " + (f"«{x['name']}»" if mad["loud"](x) else "не в себе")], [f"🌀 {name}: «{x['name']}» продлено, {wcal.span_text(mins)}"], snap)
        return done(cid, "now", "Продлено")

    a.AFF_VIEWS.update({"mad": view_mad, "mad-row": view_row, "mad-no": view_no, "mad-more": view_more})
    a.AFF_TABS.append(("mad", "Свести с ума"))

    # ---------------- «Снятие проклятия»: причина безумия в нём? ----------------
    def doubt(cid, tkey, how, snap):
        ref = tkey.partition(":")[2]
        for x in a.aff_rows(cid, ("shown",), chid=int(ref), kind="mad") if tkey.startswith("pc:") and ref.isdigit() else []:
            a.gm_hint(cid, "mad-curse", {"aff": x["id"], "how": how}, snap)

    a.mad_doubt = doubt

    @app.route("/hint/<int:hid>/madness-off", methods=["POST"])
    @a.admin_required
    def mad_uncurse(hid):
        """Причина была в проклятии: безумие ушло вместе с ним."""
        r, h = a.gm_hint_take(hid, "mad-curse")
        if r is None:
            return {"ok": True, "go": "now", "toast": ""}
        cid, snap, x = r["campaign_id"], a.Snapshot().row("gm_hints", hid), a.aff_get(h["aff"])
        a.gm_hint_close(hid)
        if x is None or x["stage"] != "shown":
            return done(cid)
        st, _, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        a.aff_cure(x, st, snap, h["how"])
        save()
        mad["relief"](x, snap)
        a.aff_log(cid, [] if mad["hush"](x) else [f"✨ {name}: стало легче"], [f"✨ {name}: снято — «{x['name']}», {h['how']}"], snap)
        return done(cid, "now", "Снято")

    # ---------------- начало сессии: причуды, о которых легко забыть ----------------
    prev_begin = a.session_begin

    def session_begin(cid, form):
        out = prev_begin(cid, form)
        for hid, *_ in a.gm_hint_rows(cid, "quirks"):
            a.gm_hint_close(hid)
        if a.aff_knob(cid, "af_remind") and any(forever(x) and acting(x) for x in a.aff_rows(cid, ("shown",), kind="mad")):
            a.gm_hint(cid, "quirks", {})
        get_db().commit()
        return out

    a.session_begin = session_begin

    # ---------------- полосы ----------------
    def strips(cid):
        out, no = [], lambda hid, label: {"label": label, "url": url_for("gm_hint_dismiss", hid=hid)}
        for hid, _, h in a.gm_hint_rows(cid, "madroll"):
            ch = a.aff_hero(cid, h["ch"])
            if ch is None:
                continue
            dice, name = "к100" + ("" if h["kind"] == "forever" or h.get("n") else " и 1к10"), MD.NAMES[h["kind"]]
            out.append({"icon": "mad", "title": f"{ch['name']}: " + (name.lower() if h.get("self") else "ждём бросок"),
                        "text": f"Впишите {dice} или выберите строку." if h.get("self") else f"{name}, {dice} с телефона игрока.",
                        "acts": [{"label": "Открыть" if h.get("self") else "Впишу сам", "main": True, "dialog": "aff-dialog", "open": f"mad:|||{hid}"}, no(hid, "Отменить")]})
        for x in a.aff_rows(cid, ("shown",), kind="mad"):
            ch = a.aff_hero(cid, x["chid"])
            if ch is not None and x["d"].get("no"):
                out.append({"icon": "mad", "title": f"{ch['name']}: «Не хочу это играть»", "text": f"«{x['name']}» не действует, пока вы не решите.",
                            "acts": [{"label": "Решить", "main": True, "dialog": "aff-dialog", "open": f"mad-no:{x['id']}"}]})
        for hid, _, h in a.gm_hint_rows(cid, "mad-curse"):
            x = a.aff_get(h["aff"])
            ch = a.aff_hero(cid, x["chid"]) if x and x["stage"] == "shown" else None
            if ch is not None:
                out.append({"icon": "mad", "title": f"{ch['name']}: {h['how']}", "text": f"«{x['name']}»" + (f", откуда: {x['d']['src']}" if x["d"].get("src") else "") + ". Причина в проклятии?",
                            "acts": [{"label": "Да, снять безумие", "main": True, "post": url_for("mad_uncurse", hid=hid), "stay": True}, no(hid, "Нет")]})
        for hid, _, h in a.gm_hint_rows(cid, "mad-over"):
            x, ch = a.aff_get(h["aff"]), a.aff_hero(cid, h["ch"])
            if ch is not None and x and x["stage"] == "cured":
                how = f", {x['d']['how']}" if x["d"].get("how") not in (None, "само") else ""
                out.append({"icon": "mad", "title": f"{ch['name']}: отпустило", "text": f"«{h['what']}» прошло{how}.",
                            "acts": [dict(no(hid, "Хорошо"), main=True), {"label": "Продлить", "dialog": "aff-dialog", "open": f"mad-more:{x['id']}"}]})
        for hid, *_ in a.gm_hint_rows(cid, "quirks"):
            live = [(a.aff_hero(cid, x["chid"]), x) for x in a.aff_rows(cid, ("shown",), kind="mad") if forever(x) and acting(x)]
            live = [(ch, x) for ch, x in live if ch is not None]
            if live:
                one = live[0][0] if len(live) == 1 and live[0][0]["owner_id"] else None
                first = {"label": "Подать повод", "main": True, "msg": msg(one, "vision")} if one else {"label": "Открыть", "main": True, "dialog": "aff-dialog", "open": "now"}
                out.append({"icon": "mad", "title": "Причуды в этой сессии", "text": "; ".join(f"{ch['name']}: {quote(x)}" for ch, x in live) + ".", "acts": [first, no(hid, "Хорошо")]})
        return out

    a.AFF_STRIPS.append(strips)

    # ---------------- «Ужас» ----------------
    def horror_heroes(cid):
        """Герои с игроками: [{id, name, ch, sub}] — бонус Харизмы и чем он лучше или хуже."""
        return a.aff_people(cid, "cha", [ch for ch in a.aff_heroes(cid) if ch["owner_id"]], plain=True)

    app.jinja_env.globals.update(horror_heroes=horror_heroes, mad_levels=MD.LEVELS, mad_when=MD.WHEN)

    @app.route("/campaign/<int:cid>/horror", methods=["POST"])
    @a.admin_required
    def horror_ask(cid):
        """Просьба о спасброске Харизмы. Сложность игроки не видят, итог узнаёт только Мастер."""
        a.get_campaign(cid)
        f, dc = request.form, to_int(request.form.get("dc"))
        people = [p for p in horror_heroes(cid) if str(p["ch"]["id"]) in f.getlist("hero")]
        if not people or dc is None or not 1 <= dc <= 40:
            return fail("Отметьте, кому, и поставьте сложность.")
        aim, note = f.get("fail") if f.get("fail") in ("short", "long") else "", words(f.get("note"), 200)
        rid = a.aff_ask(cid, people, "cha", dc, {"act": "horror", "dc": dc, "fail": aim, "what": note.split(". ")[0].rstrip(".")[:80]}, note=note, hide=False)
        get_db().commit()
        return {"ok": True, "aff": f"save:{rid}"} if request.headers.get("X-Requested-With") == "fetch" else redirect(url_for("party", cid=cid))

    def origin(m):
        return "Ужас" + (f": {m['what']}" if m.get("what") else "")

    def horror_say(m, p):
        return ("держится", "ok") if p["ok"] else (f"провал на {m['dc'] - p['total']}", "bad")

    def horror_form(cid, m, people):
        lost = [p["ch"] for p in people if p["ok"] is False]
        if not lost:
            return {"yes": "Готово", "lead": "Все выдержали."}
        if m.get("fail"):
            return {"yes": "Готово", "note": [(MD.NAMES[m["fail"]], "окно к100 уже у того, кто провалил спасбросок.")]}
        five = a.aff_knob(cid, "af_sev") == "five"          # «Короткое, при провале на 5 и больше — долгое»
        return {"form_tpl": "_aff_horror.html", "lost": lost, "long": [p["ch"]["id"] for p in people if five and p["ok"] is False and m["dc"] - p["total"] >= 5], "yes": "Дальше", "all_npc": not any(ch["owner_id"] for ch in lost)}

    def horror_apply(cid, m, people, f, snap):
        """Решено по итогам: кому короткое, кому долгое, с кем обошлось и кто бросает к100."""
        if m.get("fail"):
            return "now", ""
        self_, first, some = f.get("how") == "self", None, []
        for p in people:
            kind = f.get(f"do_{p['ch']['id']}")
            if p["ok"] is False and kind in ("short", "long"):
                hid = mad["pend"](cid, p["ch"], kind, origin(m), snap, self_=self_)
                first = first or (hid if self_ or not p["ch"]["owner_id"] else None)
                some.append(f"{p['ch']['name']}: {MD.NAMES[kind].lower()}")
        if some:
            a.log_event(cid, "🌀 Ужас. " + "; ".join(some), kind="info", gm_only=True, undo=snap.dump())
        return f"mad:|||{first}" if first else "now", "Окно к100 у игроков" if some and not first else ""

    a.AFF_ACTS["horror"] = {"title": lambda m: "Ужас", "icon": "u-mad", "strip": "mad", "say": horror_say, "form": horror_form, "apply": horror_apply, "yes": "Готово"}

    def horror_failed(cid, meta, total, dc, chid):
        """«При провале — сразу»: окно к100 приходит вслед за ответом."""
        m = (meta or {}).get("aff") or {}
        if m.get("act") == "horror" and m.get("fail") and dc and total < dc:
            ch = a.aff_hero(cid, chid)
            if ch is not None:
                mad["pend"](cid, ch, m["fail"], origin(m))

    a.ROLL_HOOKS.append(horror_failed)
