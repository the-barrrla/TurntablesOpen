"""Окно «Недуги» за ширмой Мастера: кто чем болен, «Вылечить», «Раскрыть», тайный спасбросок.

Окно — templates/_aff_win.html внутри <dialog id="aff-dialog"> на «Отряде»; содержимое приходит с сервера целиком
(GET /campaign/N/afflictions?view=…), формы отвечают {"ok", "go": какой вид открыть дальше, "toast"} — static/afflictions.js.
Вид — «имя» или «имя:что»: now, cure, reveal:12, save:5… Болезни, яды и безумие добавляют свои виды в a.AFF_VIEWS и
вкладки в a.AFF_TABS.

Тайный спасбросок — обычная просьба «Мастер просит бросок» с meta.hide: игрок видит только «Спасбросок» и число костей.
meta.aff говорит, зачем он (a.AFF_ACTS), итоги показывает это же окно. meta.self — Мастер бросит или впишет сам, окон нет.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/injuries.py и poisons.py.
"""
import json
import re

from flask import abort, render_template, request, url_for

from turntables import marks as M, tracker as T, world_calendar as wcal
from turntables.combat_rules import to_int

UNITS = [("мин", 1), ("ч", 60), ("дн.", wcal.DAY)]
AB_SHORT = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}


def install(a):
    app, get_db = a.app, a.get_db
    # ---------------- «Скрытое в сцене»: болезнь или яд ждёт героев в самой сцене ----------------
    a.AFF_SCENE = []              # {"id": вид окна, "name": «Болезни», "icon", "verb": «Заразить», "rows": fn(cid) → [(ключ, название, спасбросок)]}

    def scene_one(cid, val, title):
        """«ill:sewer-plague» → что это, какой спасбросок и какое окно открыть; ничего не нашлось — None."""
        kind, _, key = (val or "").partition(":")
        for g in a.AFF_SCENE:
            hit = next((r for r in g["rows"](cid) if r[0] == key), None) if g["id"] == kind else None
            if hit:
                return {"name": hit[1], "line": hit[2], "icon": g["icon"], "verb": g["verb"], "open": f"{kind}:{key}|{(title or '').replace('|', ' ')}|"}
        return None

    a.aff_scene_one = scene_one
    app.jinja_env.globals["aff_scene"] = lambda cid: [dict(g, opts=g["rows"](cid)) for g in a.AFF_SCENE] if a.is_admin() else []

    a.AFF_TABS = [("now", "Кто чем болен")]
    a.AFF_VIEWS = {}        # имя вида → fn(cid, что) → данные шаблона: tpl, title, icon, lead, tab
    a.AFF_ACTS = {}         # зачем спасбросок → {"title", "lead", "say", "form", "yes", "no", "apply"}
    a.AFF_LISTS = []        # «Список»: (id, название, fn(cid, раздел) → {"list_tpl", …})

    def heroes(cid):
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]

    def hero(cid, chid):
        return next((ch for ch in heroes(cid) if ch["id"] == to_int(chid)), None)

    def words(text, n=300):
        return " ".join((text or "").split())[:n]

    a.aff_heroes, a.aff_hero, a.aff_words = heroes, hero, words

    def done(cid, go="now", toast=""):
        get_db().commit()
        return {"ok": True, "go": go, "toast": toast}

    def fail(text):
        return {"ok": False, "error": text}, 400

    def log(cid, pub, gm, snap):
        """Две записи: что видят все и что только Мастер. «Отменить» — у записи Мастера, иначе игроку пришло бы «Мастер изменил…»."""
        if pub:
            a.log_event(cid, pub, kind="combat")
        a.log_event(cid, gm or pub, kind="info", gm_only=True, undo=snap.dump())

    def who_knows(x):
        """«раскрыто всем» или «знают: Вея, Мирра» — для метки на карточке."""
        who, party = x["d"].get("who") or [], [h for h in heroes(x["cid"]) if h["owner_id"]]
        if x["d"].get("tv") or party and all(h["id"] in who for h in party):
            return "раскрыто всем"
        return "знают: " + (", ".join(h["name"] for h in party if h["id"] in who) or "никто")

    a.aff_done, a.aff_fail, a.aff_log, a.aff_who_knows = done, fail, log, who_knows

    # ---------------- всё, что можно снять: недуги, состояния, истощение, травмы ----------------
    def ailments(cid, chid=None):
        """[{"id", "ch", "text", "tag", "cls", "known"}] — known: герой об этом знает."""
        out = []
        for ch in heroes(cid):
            if chid and ch["id"] != chid:
                continue
            st = a.load_char_state(ch["id"])
            mine, own_marks = a.aff_rows(cid, chid=ch["id"]), set()
            for x in mine:
                own_marks |= {m["id"] for m in a.aff_marks(st, x)}
                spec = a.AFF_KINDS[x["kind"]]
                tag, cls = spec["tag"](x, ch)
                out.append({"id": f"aff:{x['id']}", "ch": ch, "text": spec["label"](x), "tag": tag, "cls": cls, "known": x["stage"] != "hidden", "x": x})
            held = {m["cnd"] for m in st["marks"] if m["id"] in own_marks and m.get("cnd")}
            down = T.current_hp(st, a.char_ctx(ch)) == 0
            for c in st["conditions"]:
                if c["key"] in held or down and c["key"] in ("unconscious", "prone"):
                    continue
                out.append({"id": f"cond:{ch['id']}:{c['key']}", "ch": ch, "text": a.dnd_data.CONDITIONS_BY_ID[c["key"]]["name"], "tag": "видно всем", "cls": "seen", "known": True})
            if st["exhaustion"] and not any(m.get("noexh") for m in st["marks"]):
                out.append({"id": f"exh:{ch['id']}", "ch": ch, "text": f"Истощение {st['exhaustion']}", "tag": "видно всем", "cls": "seen", "known": True})
            for m in st["marks"]:
                sp, src = m.get("sp") or "", m.get("src") or ""
                if m["id"] in own_marks or m.get("eye") == "none" or not (sp.startswith("inj-") and src == "table:injuries" or src.startswith("table:madness") or sp == "contagion"):
                    continue
                text = (m.get("t") or "").split(" — ")[0]
                out.append({"id": f"mark:{ch['id']}:{m['id']}", "ch": ch, "text": text, "tag": "видно всем", "cls": "seen", "known": True, "injury": sp.startswith("inj-")})
        return out

    a.aff_ailments = ailments

    def view_now(cid, _):
        cards, sick = [], set()
        states = {}
        for x in a.aff_rows(cid, ("hidden", "shown", "known", "cured")):
            ch = hero(cid, x["chid"])
            if ch is None:
                continue
            st = states.setdefault(ch["id"], a.load_char_state(ch["id"]))
            spec = a.AFF_KINDS[x["kind"]]
            tag, cls = spec["tag"](x, ch)
            card = {"x": x, "ch": ch, "name": spec["label"](x), "tag": tag, "cls": cls, "ic": spec["icon"], "steps": steps(cid, x, spec)}
            card.update((spec["cured"](x, st) if spec.get("cured") else cured_card(x, st, spec)) if x["stage"] == "cured" else spec["card"](x, ch, st))
            cards.append(card)
            if x["stage"] != "cured":
                sick.add(ch["id"])
        rest = [i for i in ailments(cid) if not i["id"].startswith("aff:")]
        sick |= {i["ch"]["id"] for i in rest}
        cards.sort(key=lambda c: (c["x"]["stage"] == "cured", c["ch"]["name"], c["x"]["id"]))
        return {"tpl": "_aff_now.html", "title": "Недуги", "ic": "u-ill", "cards": cards, "rest": rest, "saves": open_saves(cid),
                "well": [ch["name"] for ch in heroes(cid) if ch["id"] not in sick], "any": len([c for c in cards if c["x"]["stage"] != "cured"]) + len(rest)}

    def steps(cid, x, spec):
        """Дорожка этапов: [{"name", "sub", "cls"}]."""
        at, order, said = x["d"].get("at") or {}, ["hidden", "shown", "known", "cured"], spec["subs"](x) if spec.get("subs") else {}
        if spec.get("steps") and len(spec["steps"]) == 3:
            order = ["shown", "last", "cured"]
        now_at = {"cured": "cured", "known": "known", "shown": "shown" if "last" not in order else "last", "hidden": "hidden"}[x["stage"]]
        out = []
        for key, name in zip(order, spec["steps"]):
            got = key in at or key == now_at or key == "last" and now_at == "cured"
            sub = a.aff_when(cid, at.get(key))
            if not got and key == ("shown" if "last" not in order else "cured") and x["due"] is not None and not x["d"].get("on" if "last" not in order else "-"):
                sub = a.aff_when(cid, x["due"])
            if key in said:
                sub = said[key]
            elif not got:
                sub = sub or (spec.get("sub") or {}).get(key, "")
            out.append({"name": name, "sub": sub, "cls": "now" if key == now_at else "past" if got else ""})
        return out

    def cured_card(x, st, spec):
        left = []
        if st["exhaustion"]:
            left.append(f"истощение {st['exhaustion']}, проходит за долгий отдых")
        facts = [("Чем", x["d"].get("how") or "Мастер", "")] + ([("Осталось", ", ".join(left), "")] if left else [])
        facts.append(("Игрок видит", f"«{spec['gone']}»" if (x["d"].get("back") or {}).get("stage") != "hidden" else "ничего", "" if (x["d"].get("back") or {}).get("stage") != "hidden" else "none"))
        return {"facts": facts, "acts": [{"label": "Убрать в прошлые", "url": url_for("aff_past", aid=x["id"])},
                                         {"label": spec.get("back", "Вернуть болезнь"), "url": url_for("aff_back", aid=x["id"])}]}

    def view_cure(cid, what):
        items = ailments(cid)
        picked = {what} if what else {i["id"] for i in items if not i.get("injury")}
        return {"tpl": "_aff_cure.html", "title": "Вылечить", "ic": "u-heart", "lead": "Снимается сразу, без броска и ячеек.", "items": items, "picked": picked}

    def view_reveal(cid, what):
        aid, _, to = what.partition("|")                 # «5|3» — кому рассказать, уже отмечено
        x = own(cid, aid)
        ch, spec = hero(cid, x["chid"]) or abort(404), a.AFF_KINDS[x["kind"]]
        return {"tpl": "_aff_reveal.html", "title": f"{ch['name']}: {spec['reveal'][0]}", "ic": spec["icon"], "tag": "Пока знаете только вы", "x": x, "ch": ch,
                "told": spec["told"](x), "spec": spec, "party": [h for h in heroes(cid) if h["owner_id"]], "who": x["d"].get("who") or ([to_int(to)] if to else None)}

    def view_due(cid, what):
        x = own(cid, what)
        ch, spec = hero(cid, x["chid"]) or abort(404), a.AFF_KINDS[x["kind"]]
        t = a.aff_wtime(cid)
        left = max(0, x["due"] - t) if x["due"] is not None and t is not None else 0
        unit = next((i for i in (2, 1, 0) if left and left % UNITS[i][1] == 0), 1)
        return {"tpl": "_aff_due.html", "title": f"{ch['name']}: сдвинуть срок", "ic": spec["icon"], "lead": f"{x['name']}. {spec.get('due_text', '')}".strip(), "x": x,
                "n": left // UNITS[unit][1] or 1, "unit": unit, "units": UNITS, "clock": t is not None}

    def view_blank(cid, _):
        return {"tpl": "_aff_blank.html", "title": "Тайный спасбросок", "ic": "u-dice", "lead": "У игроков будет только «Спасбросок», без повода и названия.",
                "party": save_people(cid, "con", heroes(cid)), "abilities": [("con", "Телосложение"), ("wis", "Мудрость"), ("cha", "Харизма"), ("dex", "Ловкость"), ("str", "Сила"), ("int", "Интеллект")]}

    def own(cid, aid):
        x = a.aff_get(to_int(aid) or 0)
        if x is None or x["cid"] != cid:
            abort(404)
        return x

    a.aff_own = own

    # ---------------- тайный спасбросок ----------------
    def save_people(cid, ab, chars, more=None, plain=False):
        """Герои для выбора: [{"ch", "sub": «ТЕЛ +6, преимущество», "n"}]; more(ch) → {"adv": [...], "dis": [...], "note": "", "immune": ""}.
        plain — бросок открытый (ужас): настройка «Преимущество в тайном спасброске» его не касается."""
        out, how = [], "die" if plain else a.aff_knob(cid, "af_adv")
        for ch in chars:
            i, m = a.fear_info(ch, ab), more(ch) if more else {}
            adv, dis = i["adv"] + list(m.get("adv") or []), i["dis"] + list(m.get("dis") or [])
            mode = "adv" if adv and not dis else "dis" if dis and not adv else ""
            mode = mode if how != "none" else ""
            why = (adv if mode == "adv" else dis) if mode else []
            sub = f"{AB_SHORT[ab]} {i['bonus']}" + (f", {'преимущество' if mode == 'adv' else 'помеха'}{(' +5' if mode == 'adv' else ' −5') if how == 'plus' else ''}: {', '.join(why).lower()}" if mode else "")
            n = i["n"]
            if how == "plus" and mode:         # числом, как у пассивных проверок: вторую кость игрок не увидит
                n, mode, why = n + (5 if mode == "adv" else -5), "", []
            out.append({"ch": ch, "n": n, "mode": mode, "why": why, "sub": m.get("immune") or sub + (f", {m['note']}" if m.get("note") else ""), "immune": bool(m.get("immune"))})
        return out

    def ask(cid, people, ab, dc, aff, note="", self_=False, show=(), hide=True):
        """Просьба о тайном спасброске. people — из save_people; show — id тех, у кого окно «для вида».
        hide=False — игроки видят, что бросают (ужас: «Спасбросок: Харизма»), но итог всё равно только у Мастера."""
        db = get_db()
        meta = {**({"hide": 1} if hide else {}), "aff": dict(aff, show=list(show)), "modes": {str(p["ch"]["id"]): p["mode"] for p in people if p["mode"]},
                "why": {str(p["ch"]["id"]): p["why"] for p in people if p["mode"]}, "said": {str(p["ch"]["id"]): p["sub"] for p in people}}
        if self_:
            meta["self"] = 1
        rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, '', ?, ?, ?, 0, ?)",
                         (cid, a.roll_label("save", ab), dc, note, a.now(), json.dumps(meta, ensure_ascii=False))).lastrowid
        db.executemany("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", [(rid, p["ch"]["id"], p["n"]) for p in people])
        a.log_event(cid, f"🎲 {a.AFF_ACTS[aff['act']]['title'](aff)}: {'тайный ' if hide else ''}спасбросок — " + ", ".join(p["ch"]["name"] for p in people), kind="scene", gm_only=True)
        a.bump(cid)
        return rid

    a.aff_people, a.aff_ask = save_people, ask

    def save_row(rid, cid):
        r = get_db().execute("SELECT * FROM roll_requests WHERE id = ? AND campaign_id = ?", (to_int(rid) or 0, cid)).fetchone()
        meta = json.loads(r["meta"] or "{}") if r else {}
        return (r, meta) if "aff" in meta else (None, {})

    def save_people_rows(r, meta):
        """Кому бросать и что вышло: [{"ch", "sub", "wait", "total", "ok", "dice", "two", "url", "show"}]."""
        chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (r["campaign_id"],))}
        out = []
        for t in get_db().execute("SELECT * FROM roll_request_to WHERE request_id = ?", (r["id"],)):
            ch = chars.get(t["character_id"])
            if ch is None:
                continue
            show = ch["id"] in (meta["aff"].get("show") or [])
            wait, total = t["die1"] is None, None if t["rolled"] is None else t["rolled"] + t["bonus"]
            dice = "" if wait else f"выпало {t['die1']}" if t["die2"] is None else f"две кости: {t['die1']} и {t['die2']}"
            out.append({"ch": ch, "wait": wait, "total": total, "ok": None if wait else r["dc"] is None or total >= r["dc"], "show": show,
                        "sub": meta.get("said", {}).get(str(ch["id"]), "") + (", окно для вида" if show else "") if wait else f"{dice}, {r['label'].split(': ')[-1][:3].upper()} {a.dnd_data.fmt_mod(t['bonus'])}",
                        "two": bool((meta.get("modes") or {}).get(str(ch["id"]))), "url": url_for("roll_answer", rid=r["id"], chid=ch["id"])})
        return out

    a.aff_save_rows = save_people_rows

    def open_saves(cid):
        """Незакрытые тайные спасброски: [(просьба, meta, строки)]."""
        out = []
        for r in get_db().execute("SELECT * FROM roll_requests WHERE campaign_id = ? AND closed = 0 AND meta LIKE '%\"aff\"%' ORDER BY id", (cid,)):
            meta = json.loads(r["meta"] or "{}")
            if "aff" in meta:
                people = save_people_rows(r, meta)
                if people:
                    out.append({"r": r, "meta": meta, "people": people, "title": a.AFF_ACTS[meta["aff"]["act"]]["title"](meta["aff"]),
                                "wait": [p for p in people if p["wait"]]})
        return out

    a.aff_open_saves = open_saves

    def view_save(cid, what):
        r, meta = save_row(what, cid)
        if r is None or r["closed"]:
            return view_now(cid, "") | {"tab": "now"}
        act, people = a.AFF_ACTS[meta["aff"]["act"]], save_people_rows(r, meta)
        waiting = [p for p in people if p["wait"]]
        ab = r["label"].split(": ")[-1]
        for p in people:
            if not p["wait"]:
                p["word"], p["cls"] = ("для вида", "im") if p["show"] else act["say"](meta["aff"], p)
        out = {"tpl": "_aff_save.html", "title": act["title"](meta["aff"]), "ic": act.get("icon", "u-dice"), "tag": "Итоги видите только вы", "r": r, "meta": meta,
               "people": people, "waiting": waiting, "live": bool(waiting), "by_gm": bool(meta.get("self")), "act": act,
               "lead": f"{ab}" + (f", Сл {r['dc']}" if r["dc"] else "") + "."}
        if not waiting:
            out.update(act["form"](cid, meta["aff"], people) if act.get("form") else {})
        return out

    def view_list(cid, what):
        name, _, sub = what.partition("/")            # «psn/contact» — раздел списка
        i = next((x for x in a.AFF_LISTS if x[0] == name), a.AFF_LISTS[0])
        return {"tpl": "_aff_list.html", "title": "Недуги", "ic": "u-ill", "lists": [x[:2] for x in a.AFF_LISTS], "list_id": i[0], "tab": "list", **i[2](cid, sub)}

    a.AFF_VIEWS.update({"list": view_list, "now": view_now, "cure": view_cure, "reveal": view_reveal, "due": view_due, "blank": view_blank, "save": view_save})
    a.AFF_ACTS["blank"] = {"title": lambda m: "Тайный спасбросок", "say": lambda m, p: ("успех", "ok") if p["ok"] else ("провал", "bad"),
                           "yes": "Готово", "apply": lambda cid, m, people, form, snap: ("now", "")}

    @app.route("/campaign/<int:cid>/afflictions")
    @a.admin_required
    def aff_window(cid):
        c = a.get_campaign(cid)
        name, _, what = (request.args.get("view") or "now").partition(":")
        fn = a.AFF_VIEWS.get(name) or view_now
        ctx = fn(cid, what)
        ctx.setdefault("tab", name if name in dict(a.AFF_TABS) else "")
        return render_template("_aff_win.html", c=c, tabs=a.AFF_TABS + ([("list", "Список")] if a.AFF_LISTS else []), view=f"{name}:{what}" if what else name, **ctx)

    @app.route("/campaign/<int:cid>/afflictions/ask", methods=["POST"])
    @a.admin_required
    def aff_blank(cid):
        """Тайный спасбросок без последствий: «дурное предчувствие», холодная вода, для отвода глаз."""
        a.get_campaign(cid)
        f = request.form
        chosen = [ch for ch in heroes(cid) if str(ch["id"]) in f.getlist("hero")]
        ab = f.get("ab") if f.get("ab") in AB_SHORT else "con"
        dc = to_int(f.get("dc"))
        if not chosen:
            return fail("Отметьте, кому прислать окно.")
        rid = ask(cid, save_people(cid, ab, chosen), ab, dc if dc and 1 <= dc <= 40 else None, {"act": "blank"}, note=words(f.get("note"), 200))
        return done(cid, f"save:{rid}")

    @app.route("/campaign/<int:cid>/afflictions/save/<int:rid>", methods=["POST"])
    @a.admin_required
    def aff_save_post(cid, rid):
        """Итоги тайного спасброска: do=apply — применить, skip — оставить как было, cancel — отменить просьбу."""
        r, meta = save_row(rid, cid)
        if r is None or r["closed"]:
            return done(cid)
        do, act, snap = request.form.get("do"), a.AFF_ACTS[meta["aff"]["act"]], a.Snapshot()
        go, toast = "now", ""
        if do == "apply":
            people = save_people_rows(r, meta)
            if any(p["wait"] for p in people):
                return fail("Ответили ещё не все.")
            out = act["apply"](cid, meta["aff"], people, request.form, snap)
            if isinstance(out, str):
                return fail(out)
            go, toast = out
        elif do == "skip" and act.get("skip"):
            act["skip"](cid, meta["aff"], snap)
        get_db().execute("UPDATE roll_requests SET closed = 1 WHERE id = ?", (rid,))
        a.bump(cid)
        return done(cid, go, toast)

    # ---------------- вылечить, вернуть, раскрыть ----------------
    @app.route("/campaign/<int:cid>/afflictions/cure", methods=["POST"])
    @a.admin_required
    def aff_cure_post(cid):
        a.get_campaign(cid)
        f = request.form
        picked = set(f.getlist("item"))
        items = [i for i in ailments(cid) if i["id"] in picked]
        if not items:
            return fail("Отметьте, что снять.")
        say, snap, pub, gm = words(f.get("words")), a.Snapshot(), [], []
        by = {}
        for i in items:
            by.setdefault(i["ch"]["id"], []).append(i)
        for chid, mine in by.items():
            st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{chid}", cid, snap)
            ch, gone = mine[0]["ch"], []
            for i in mine:
                kind, *ref = i["id"].split(":")
                if kind == "aff":
                    x, spec = i["x"], a.AFF_KINDS[i["x"]["kind"]]
                    a.aff_cure(x, st, snap, "Мастер")
                    loud = i["known"] and not (spec.get("mum") and spec["mum"](x))          # причуду видят только игрок и Мастер
                    (pub if loud else gm).append(f"{name}: " + (spec["log"] if loud else f"снято — {i['text']}"))
                    if i["known"] and spec.get("relief") and len(mine) == 1 and not say:
                        spec["relief"](x, snap)
                    elif i["known"]:
                        gone.append(i["text"] if spec.get("relief") else spec["gone"])
                    if loud:
                        gm.append(f"{name}: снято — {i['text']}")
                elif kind == "cond":
                    for m in [m for m in st["marks"] if m.get("cnd") == ref[1]]:
                        M.remove(st, m["id"])
                    T._remove_condition(st, ref[1])
                    pub.append(f"{name}: прошло — {i['text'].lower()}")
                elif kind == "exh":
                    st["exhaustion"] = 0
                    pub.append(f"{name}: прошло — истощение")
                else:
                    m = M.find(st, ref[1])
                    if m and i.get("injury"):
                        a.injury_drop(st, m)
                    elif m:
                        M.remove(st, m["id"])
                    pub.append(f"{name}: прошло — {i['text'][:1].lower() + i['text'][1:]}")
                if kind != "aff":
                    gone.append(i["text"])
            save()
            if say or gone:         # чего герой не знал, о том карточка молчит: только слова Мастера, одинаковые для всех
                a.hero_notice(cid, ch, "Исцеление" if say or len(gone) > 1 or gone[0] not in {s["gone"] for s in a.AFF_KINDS.values()} else gone[0], say,
                              [("Прошло", ", ".join(gone))] if say and gone or len(gone) > 1 or gone and gone[0] not in {s["gone"] for s in a.AFF_KINDS.values()} else [],
                              icon="heart", tone="good", snap=snap)
        lines = ([f"✨ {say}"] if say else []) + pub
        log(cid, lines if f.get("tv") == "1" else [], gm or lines, snap)
        return done(cid, "now", "Снято")

    @app.route("/affliction/<int:aid>/back", methods=["POST"])
    @a.admin_required
    def aff_back(aid):
        x = a.aff_get(aid) or abort(404)
        if x["stage"] != "cured":
            return done(x["cid"])
        snap = a.Snapshot()
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", x["cid"], snap)
        a.aff_uncure(x, st, ctx, snap)
        save()
        a.log_event(x["cid"], f"{name}: снова — {a.AFF_KINDS[x['kind']]['label'](x)}", kind="info", gm_only=True, undo=snap.dump())
        return done(x["cid"])

    @app.route("/affliction/<int:aid>/past", methods=["POST"])
    @a.admin_required
    def aff_past(aid):
        x = a.aff_get(aid) or abort(404)
        if x["stage"] == "cured":
            a.aff_put(x, stage="past")
        return done(x["cid"])

    @app.route("/affliction/<int:aid>/due", methods=["POST"])
    @a.admin_required
    def aff_due(aid):
        """«Сдвинуть срок»: через сколько — от сейчас."""
        x = a.aff_get(aid) or abort(404)
        n, unit, t = to_int(request.form.get("n")), to_int(request.form.get("unit")), a.aff_wtime(x["cid"])
        if t is None:
            return fail("Часы мира не заданы: срок считать не от чего.")
        if n is None or not 0 <= n <= 9999 or unit not in (0, 1, 2):
            return fail("Впишите, через сколько.")
        snap = a.Snapshot().row("afflictions", aid)
        x["due"] = t + n * UNITS[unit][1]
        x["d"].pop("later", None)
        a.aff_put(x, snap)
        a.log_event(x["cid"], f"{x['name']}: срок сдвинут — {a.aff_when(x['cid'], x['due'])}", kind="info", gm_only=True, undo=snap.dump())
        return done(x["cid"])

    @app.route("/affliction/<int:aid>/reveal", methods=["POST"])
    @a.admin_required
    def aff_reveal(aid):
        """«Раскрыть»: кто узнаёт, что рассказать, показать ли на телевизоре и в общем логе."""
        x = a.aff_get(aid) or abort(404)
        cid, f, spec = x["cid"], request.form, a.AFF_KINDS[x["kind"]]
        party = [h for h in heroes(cid) if h["owner_id"]]
        who = [h for h in party if str(h["id"]) in f.getlist("who")]
        if not who and f.get("tv") != "1":
            return fail("Отметьте, кто узнаёт.")
        snap = a.Snapshot()
        st, ctx, save, _, name, _ = a.subject_by_key(f"pc:{x['chid']}", cid, snap)
        told = spec["told"](x)
        x["d"].update(who=[h["id"] for h in who], tv=int(f.get("tv") == "1"), told={k: 1 for k, *_ in told if f.get(f"tell_{k}")}, words=words(f.get("words")))
        over = x["stage"] == "cured"                  # яд уже отработал: рассказ — о прошлом, снова действовать он не начнёт
        x["d"].setdefault("at", {}).setdefault("known", a.aff_wtime(cid))
        a.aff_put(x, snap, None if over else "known")
        a.aff_rename(x, st)
        save()
        shown = told_view(x)
        for h in who:
            a.hero_notice(cid, h, shown["name"], shown["words"], shown["lines"], icon=x["kind"], tone="known", snap=snap,
                          about="" if h["id"] == x["chid"] else name)
        tail = f"{spec['reveal'][1]} — {shown['name']}" if shown["name"] != spec["unnamed"] else f"{spec['reveal'][1]}, подробности известны"
        log(cid, [f"{name}: {tail}"] if x["d"]["tv"] else [], [f"{name}: раскрыто — {x['name']}. " + a.aff_who_knows(x)], snap)
        return done(cid, "now", "Раскрыто")

    def told_view(x):
        """Что рассказано игрокам: {"name", "words", "lines": [(жирно, текст)]}."""
        spec, told = a.AFF_KINDS[x["kind"]], x["d"].get("told") or {}
        parts = {k: (title, text) for k, title, text, _ in spec["told"](x)}
        return {"name": x["name"] if told.get("name") else spec["unnamed"], "words": x["d"].get("words", ""),
                "lines": [(parts[k][0], parts[k][1]) for k in parts if k != "name" and told.get(k)]}

    a.aff_told = told_view

    # ---------------- кнопка и полосы ----------------
    def badge(cid):
        """Цифра на кнопке «Недуги»: сколько недугов идёт сейчас."""
        return get_db().execute("SELECT COUNT(*) FROM afflictions a JOIN characters c ON c.id = a.character_id WHERE a.campaign_id = ? AND a.stage IN ('hidden', 'shown', 'known')"
                                " AND c.status = 'alive'", (cid,)).fetchone()[0]

    app.jinja_env.globals["aff_badge"] = badge

    def strips(cid):
        out = []
        for s in open_saves(cid):
            who = ", ".join(p["ch"]["name"] for p in (s["wait"] or s["people"]))
            icon = a.AFF_ACTS[s["meta"]["aff"]["act"]].get("strip", "ill")
            if s["wait"] and s["meta"].get("self"):
                out.append({"icon": icon, "title": f"{who}: впишите бросок", "text": s["title"], "acts": [{"label": "Вписать", "main": True, "dialog": "aff-dialog", "open": f"save:{s['r']['id']}"}]})
            elif s["wait"]:
                out.append({"icon": icon, "title": f"{who}: ждём бросок", "text": s["title"], "acts": [{"label": "Открыть", "quiet": True, "dialog": "aff-dialog", "open": f"save:{s['r']['id']}"}]})
            else:
                out.append({"icon": icon, "title": f"{s['title']}: " + ("ответ пришёл" if len(s["people"]) == 1 else "ответили все"), "text": who,
                            "acts": [{"label": "Посмотреть итог", "main": True, "dialog": "aff-dialog", "open": f"save:{s['r']['id']}"}]})
        return out

    a.AFF_STRIPS.append(strips)
