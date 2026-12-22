"""Флаконы у героев: противоядие, набор отравителя, глоток из незнакомого флакона, «Подсыпать».

Противоядие — час мира с преимуществом на спасброски от яда (метка sp="antitoxin", её читает poisons.resist).
Набор отравителя: проверка Интеллекта, итог подводит сайт — 10 говорит, яд ли это, 20 — что он делает. Называть ли яд, решает Мастер
(полоса «свойства яда ясны»).
«Отпить» и «Подсыпать» решает Мастер: к нему приходит полоса.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/poison_secret.py.
"""
import json

from flask import abort, request, url_for

from turntables import marks as M
from turntables import poisons_data as P
from turntables.combat_rules import to_int

HOUR, DAY = 60, 1440
KIT, KIT_NAME = "tool:poisoners-kit", "набор отравителя"
DC_IS, DC_FX = 10, 20
SLIP = {"ingested": ("Подсыпать", "подсыпать", "В чью кружку или еду?", "В кружку стражнику у ворот"),
        "contact": ("Намазать", "намазать", "На что намазать?", "На ручку двери в покои"),
        "inhaled": ("Распылить", "распылить", "Где распылить?", "В караулке, через щель в двери")}


def jl(s):
    try:
        return json.loads(s or "{}")
    except ValueError:
        return {}


def install(a):
    app, get_db = a.app, a.get_db

    def item_of(iid):
        """Предмет героя, его данные и сам герой; чужой предмет — отказ."""
        r = get_db().execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc'", (iid,)).fetchone()
        if r is None:
            abort(404)
        ch = a.get_character(r["owner_id"])
        if not a.can_edit(ch):
            abort(403)
        return r, jl(r["data"]), ch

    def put(iid, d, name=None):
        get_db().execute("UPDATE items SET data = ?" + (", name = ?" if name else "") + " WHERE id = ?", (json.dumps(d, ensure_ascii=False), *([name] if name else []), iid))

    def is_antidote(it):
        d = it.get("data") or {}
        return not d.get("unid") and it.get("qty") and (d.get("srd") == "antitoxin" or (it.get("name") or "").strip().lower() == "противоядие")

    def true_poison(d, name):
        """Что за яд в неопознанном флаконе — или None."""
        p = d.get("true_psn")
        if isinstance(p, dict):
            return P.clean(p)
        return P.BY_ID.get(p) or (P.BY_ID["poison-basic"] if d.get("true_srd") == "poison-basic" else P.by_name(d.get("true_name") or ""))

    # ---------------- противоядие ----------------
    @app.route("/item/<int:iid>/antidote", methods=["GET", "POST"])
    @a.login_required
    def item_antidote(iid):
        """«Выпить» — без target, «Дать другому» — target с номером героя. Флакон тратится, в бою уходит действие."""
        r, d, ch = item_of(iid)
        cid = ch["campaign_id"]
        if not is_antidote({"data": d, "qty": r["qty"], "name": r["name"]}):
            return a.item_back(ch, error="Флакон пуст." if r["qty"] < 1 else "Это не противоядие.")
        party = [c for c in a.load_characters("c.campaign_id = ?", (cid,)) if c["status"] == "alive" and c["id"] != ch["id"] and (c["owner_id"] or a.is_admin())] if cid else []
        cb, crow = a.combat_row_of(cid, f"pc:{ch['id']}") if cid else (None, None)
        if request.method == "GET":
            return {"ok": True, "name": r["name"], "text": "Час: преимущество на спасброски от яда. Полученный урон и отравление не снимает.", "ask": "Кому дать?", "btn": "Дать",
                    "targets": [{"id": c["id"], "name": c["name"], "sub": ""} for c in party], "none": "Рядом никого из отряда.", "combat": crow is not None}
        to = to_int(request.form.get("target"))
        who = next((c for c in party if c["id"] == to), None) if to else ch
        if who is None:
            return a.item_back(ch, error="Выберите, кому дать.")
        snap = a.Snapshot().item(iid)
        if cid:
            st, _, save, _, name, _ = a.subject_by_key(f"pc:{who['id']}", cid, snap)
            wt = a.aff_wtime(cid)
        else:
            return a.item_back(ch, error="Герой не в кампании.")
        M.add(st, "other", "Противоядие: преимущество на спасброски от яда", same=False, sp="antitoxin", mins=HOUR, **({"ends": wt + HOUR} if wt is not None else {}))
        save()
        get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (iid,))
        if crow is not None:
            snap.combat(cid)
            econ = dict(jl(crow["econ"]), action=True)
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), crow["id"]))
        a.log_event(cid, f"🧪 {ch['name']}: противоядие" + (f" → {who['name']}" if who["id"] != ch["id"] else ""), kind="item", undo=snap.dump())
        a.bump(cid)
        get_db().commit()
        return a.item_back(ch, ok=f"{who['name']}: противоядие действует час.")

    # ---------------- набор отравителя ----------------
    def kit(ch):
        """Есть ли у героя набор отравителя: владение или сам набор в сумке."""
        own = (ch.get("calc") or {}).get("proficiencies", {}).get("owned") or []
        return KIT in own or any(i["name"].lower().startswith(KIT_NAME) and i["qty"] > 0 for i in a.load_items(ch["id"]))

    a.poison_kit = kit

    @app.route("/item/<int:iid>/assay", methods=["POST"])
    @a.login_required
    def item_assay(iid):
        """«Набором отравителя»: герою — окно проверки Интеллекта, дальше решает сайт (ROLL_HOOKS)."""
        r, d, ch = item_of(iid)
        cid, db = ch["campaign_id"], get_db()
        if not d.get("unid") or r["kind"] != "consumable" or not cid or not ch["owner_id"] or not kit(ch):
            return a.item_back(ch, error="Проверить не получится.")
        if d.get("is_psn") == "fx":
            return a.item_back(ch, error="Свойства этого яда уже известны.")
        wt = a.aff_wtime(cid)
        if "assayed" in d and (wt is None or d["assayed"] is None or wt < d["assayed"] + DAY):       # одна попытка в день, иначе 20 выпадет рано или поздно
            return a.item_back(ch, error="Этот флакон сегодня уже проверяли." if wt is not None else "Этот флакон уже проверяли.")
        put(iid, dict(d, assayed=wt))
        calc = ch["calc"]
        bonus = a.dnd_data.mod(next(x["score"] for x in calc["abilities"] if x["id"] == "int")) + (calc.get("prof_n", 2) if KIT in calc["proficiencies"]["owned"] else 0)
        rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, 'Интеллект: набор отравителя', '', NULL, ?, ?, 0, ?)",
                         (cid, f"Флакон: {r['name']}"[:200], a.now(), json.dumps({"assay": iid}))).lastrowid
        db.execute("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", (rid, ch["id"], bonus))
        a.log_event(cid, f"🎲 {ch['name']}: набор отравителя, «{r['name']}»", kind="scene", gm_only=True)
        a.bump(cid)
        db.commit()
        return a.item_back(ch, ok="Окно проверки открыто.")

    def assayed(cid, meta, total, dc, chid):
        iid = (meta or {}).get("assay")
        r = get_db().execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?", (iid or 0, chid)).fetchone() if iid else None
        d = jl(r["data"]) if r else {}
        if not r or not d.get("unid"):
            return
        ch, p, snap, note = a.get_character(chid), true_poison(d, r["name"]), a.Snapshot().item(iid), lambda *t, **k: a.hero_notice(cid, ch, *t, icon="psn", own=True, snap=snap, **k)
        if total >= DC_FX and p:
            how, fx = P.KIND_HOW.get(p.get("kind"), ""), P.deed(p)
            d.update(is_psn="fx", psn_fx=f"{how} {fx}".strip())
            put(iid, d)
            note("Это яд", fx, [(f"Флакон: {r['name']}", how), ("Название", "пока неизвестно")])
            text = f"{ch['name']}: «{r['name']}» — яд, свойства ясны"
            a.gm_hint(cid, "psnname", {"ch": chid, "item": iid, "shown": r["name"], "name": d.get("true_name") or p["name"]}, snap)
        elif total >= DC_IS:
            d["is_psn"] = "yes" if p else "no"
            put(iid, d)
            note("Это яд" if p else "Яда нет", "Какой, пока неизвестно." if p else "Что это, набор не скажет.", [(f"Флакон: {r['name']}", "")])
            text = f"{ch['name']}: «{r['name']}» — " + ("яд, какой — неизвестно" if p else "яда нет")
        else:
            note("Понять не вышло", "Осадок ни о чём не говорит.", [(f"Флакон: {r['name']}", "")])
            text = f"{ch['name']}: «{r['name']}», набор отравителя не помог"
        a.log_event(cid, text, kind="item", undo=snap.dump(), private_to=ch["owner_id"])
        a.log_event(cid, f"{text} ({total}). На самом деле: {d.get('true_name') or r['name']}", kind="info", gm_only=True)

    a.ROLL_HOOKS.append(assayed)

    def nameless(h):
        """Флакон из полосы «свойства яда ясны»: он ещё у героя и ещё без названия — или None."""
        r = get_db().execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?", (h["item"], h["ch"])).fetchone()
        return r if r is not None and r["qty"] > 0 and jl(r["data"]).get("unid") else None

    @app.route("/hint/<int:hid>/poison-name", methods=["POST"])
    @a.admin_required
    def poison_name(hid):
        """«Назвать яд»: герою, который определил его действие, открывается и название."""
        h, d = a.gm_hint_take(hid, "psnname")
        if h is None:
            return {"ok": True, "gone": True}
        cid, r, snap = h["campaign_id"], nameless(d), a.Snapshot().row("gm_hints", hid)
        a.gm_hint_close(hid)
        if r is not None:
            ch, data = a.get_character(d["ch"]), jl(r["data"])
            p = true_poison(data, r["name"])
            snap.item(r["id"])
            name = a.item_unveil(r["id"], data, r["name"])
            a.hero_notice(cid, ch, name, P.deed(p) if p else "", [(f"Флакон: {r['name']}", P.KIND_HOW.get(p.get("kind"), "") if p else "")], tone="known", snap=snap)
            a.log_event(cid, f"{ch['name']}: «{r['name']}» — это «{name}»", kind="item", undo=snap.dump(), private_to=ch["owner_id"])
        a.bump(cid)
        get_db().commit()
        return a.combat_back(cid)

    # ---------------- «Отпить» из незнакомого флакона ----------------
    def sipped(ch, r, d):
        """Во флаконе проглатываемый яд: Мастеру — полоса с готовой формой «Отравить». Игроку сайт ничего не говорит."""
        p = true_poison(d, r["name"])
        if p and p.get("kind") == "ingested" and not any(h.get("item") == r["id"] for _, _, h in a.gm_hint_rows(ch["campaign_id"], "sip")):
            key = d["true_psn"] if isinstance(d.get("true_psn"), str) else next((q["id"] for q in a.psn_all(ch["campaign_id"]) if q["name"] == p["name"]), p.get("id", ""))
            a.gm_hint(ch["campaign_id"], "sip", {"ch": ch["id"], "item": r["id"], "shown": r["name"], "p": key, "name": p["name"]})

    a.poison_sipped = sipped

    # ---------------- «Подсыпать»: просьба игрока ----------------
    def slip_view(it, ch):
        """Флакон не для оружия — подпись кнопки «Подсыпать», иначе ''. Неопознанный флакон себя не выдаёт."""
        d = it.get("data") or {}
        p = P.of_item(d, it.get("name")) if not d.get("unid") and it.get("qty") else None
        me = a.current_user()
        if not p or p.get("kind") not in SLIP or not ch["campaign_id"] or not me or me["id"] != ch["owner_id"]:
            return ""
        return SLIP[p["kind"]][0]

    @app.route("/item/<int:iid>/slip", methods=["GET", "POST"])
    @a.login_required
    def item_slip(iid):
        r, d, ch = item_of(iid)
        p = P.of_item(d, r["name"]) if not d.get("unid") else None
        if not p or p.get("kind") not in SLIP or r["qty"] < 1 or not ch["campaign_id"]:
            return a.item_back(ch, error="Из этого флакона не выйдет.")
        label, verb, ask, hold = SLIP[p["kind"]]
        if request.method == "GET":
            return {"ok": True, "name": r["name"], "text": p.get("text", ""), "field": ask, "hold": hold, "btn": "Отправить Мастеру", "targets": [], "note": "Что вышло, решит Мастер. Флакон пока ваш."}
        text = a.aff_words(request.form.get("text"), 200)
        if not text:
            return a.item_back(ch, error=ask)
        a.gm_hint(ch["campaign_id"], "slip", {"ch": ch["id"], "name": ch["name"], "item": iid, "p": p["name"], "kind": p["kind"], "text": text})
        a.notify_admins(f"{ch['name']}: {verb} «{p['name']}» — {text}", url_for("party", cid=ch["campaign_id"]), ch["campaign_id"])
        get_db().commit()
        return a.item_back(ch, ok="Мастер увидит вашу просьбу.")

    @app.route("/hint/<int:hid>/slip", methods=["POST"])
    @a.admin_required
    def poison_slip(hid):
        """Просьба «подсыпать»: do=spend — доза ушла, ask — сначала Ловкость рук, no — не вышло, доза цела."""
        h, d = a.gm_hint_take(hid, "slip")
        if h is None:
            return {"ok": True, "gone": True}
        cid, db, do, snap = h["campaign_id"], get_db(), request.form.get("do"), a.Snapshot()
        ch = a.get_character(d["ch"])
        r = db.execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?", (d["item"], d["ch"])).fetchone()
        if do == "ask":
            from turntables.chase_rules import ask_roll
            if ask_roll(a, cid, ch, "skill", "sleight", None, f"{SLIP[d['kind']][0]}: {d['p']}", {"slip": hid}):
                db.execute("UPDATE gm_hints SET data = ? WHERE id = ?", (json.dumps(dict(d, asked=1), ensure_ascii=False), hid))
                db.commit()
            return a.combat_back(cid)
        snap.row("gm_hints", hid)
        a.gm_hint_close(hid)
        if do == "spend" and r is not None and r["qty"] > 0:
            snap.item(r["id"])
            db.execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (r["id"],))
            a.hero_notice(cid, ch, "Получилось", d["text"], [(d["p"], "доза потрачена")], snap=snap)
        else:
            a.hero_notice(cid, ch, "Не вышло", d["text"], [(d["p"], "доза цела")], snap=snap)
        a.log_event(cid, f"{ch['name']}: {SLIP[d['kind']][1]} «{d['p']}» ({d['text']}) — " + ("доза потрачена" if do == "spend" else "не вышло"), kind="item", gm_only=True, undo=snap.dump())
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    def slid(cid, meta, total, dc, chid):
        """Ловкость рук брошена: итог — в ту же полосу."""
        hid = (meta or {}).get("slip")
        h, d = a.gm_hint_take(hid, "slip") if hid else (None, {})
        if h is not None:
            get_db().execute("UPDATE gm_hints SET data = ? WHERE id = ?", (json.dumps(dict(d, total=total), ensure_ascii=False), hid))

    a.ROLL_HOOKS.append(slid)

    def strips(cid):
        out = []
        for hid, _, h in a.gm_hint_rows(cid, "sip"):
            ch = a.aff_hero(cid, h["ch"])
            if ch is not None:
                out.append({"icon": "psn", "title": f"{ch['name']}: глоток из флакона «{h['shown']}»", "text": f"Внутри «{h['name']}», проглатываемый яд. Игрок этого не знает.",
                            "acts": [{"label": "Отравить", "main": True, "dialog": "aff-dialog", "open": f"psn:{h['p']}|{h['shown']}|{ch['id']}|{h['item']}"},
                                     {"label": "Ничего не случилось", "url": url_for("gm_hint_dismiss", hid=hid), "quiet": True}]})
        for hid, _, h in a.gm_hint_rows(cid, "psnname"):
            ch = a.aff_hero(cid, h["ch"])
            if ch is not None and nameless(h) is not None:
                out.append({"icon": "psn", "title": f"{ch['name']}: свойства яда ясны", "text": f"Флакон «{h['shown']}», на самом деле «{h['name']}». Игрок прочитал, что яд делает, но не название.",
                            "acts": [{"label": "Назвать яд", "main": True, "url": url_for("poison_name", hid=hid)},
                                     {"label": "Не называть", "url": url_for("gm_hint_dismiss", hid=hid), "quiet": True}]})
        for hid, _, h in a.gm_hint_rows(cid, "slip"):
            url, label = url_for("poison_slip", hid=hid), SLIP[h["kind"]][1]
            tail = f" Ловкость рук: {h['total']}." if h.get("total") is not None else " Ждём Ловкость рук." if h.get("asked") else ""
            acts = [{"label": "Дозу потратить", "main": True, "url": url, "fields": {"do": "spend"}}]
            acts += [] if h.get("asked") else [{"label": "Попросить Ловкость рук", "url": url, "fields": {"do": "ask"}}]
            out.append({"icon": "psn", "title": f"{h['name']}: {label} «{h['p']}»", "text": f"Игрок пишет: «{h['text']}».{tail}",
                        "acts": acts + [{"label": "Не вышло", "url": url, "fields": {"do": "no"}, "quiet": True}]})
        return out

    a.AFF_STRIPS.append(strips)
    app.jinja_env.globals.update(poison_antidote=lambda it, ch: bool(is_antidote(it)) and bool(ch["campaign_id"]), poison_slip_label=slip_view, poison_has_kit=kit)
