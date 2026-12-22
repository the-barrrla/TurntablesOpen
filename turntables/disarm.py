"""«Выбить оружие» (Руководство Мастера, гл. 9): бросок атаки против Атлетики или Акробатики цели.

Настройка кампании в карточке «Дополнительные правила Руководства Мастера», по умолчанию выключена. Это общее действие
рядом с «Захватом» и «Толчком» и тем же окном состязания (turntables/common_actions.py): вместо Атлетики нападающий бросает
атаку. Успех — урона нет, предмет падает. Предмет держат двумя руками — атака с помехой; цель крупнее нападающего бросает
с преимуществом, мельче — с помехой; при равенстве предмет остаётся в руках.

Упавшее лежит в combats.extra["dropped"] и видно всем в карточке боя («На земле»). Поднять может любой участник: оттуда, с панели
хода (turntables/turn_panel.py), а Мастер на поле — ещё и у выбранной фишки (static/vtt-tactic.js). Вещь героя
с листа не пропадает: снимается отметка «в руках», а если её унёс другой герой — переходит к нему.
Подключение: install(app_module) из turntables/combat_plus.py, после common_actions.
"""
import json
import secrets

from flask import abort, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import combat_rules as CR
from turntables import inventory as INV

TWO = "d-two"              # причина ▼ «держат двумя руками»


def weapon_of(name):
    """Оружие справочника по названию действия из статблока («Короткий лук (только гоблин)») или None."""
    low = (name or "").strip().lower()
    hits = [w for w in INV.WEAPONS.values() if low.startswith(w["name"].lower())]
    return max(hits, key=lambda w: len(w["name"])) if hits else None


def size_mode(att, tgt):
    """Бросок цели по размеру: (режим, пояснение)."""
    if tgt > att:
        return "adv", "крупнее нападающего"
    if tgt < att:
        return "dis", "мельче нападающего"
    return "", ""


def pick_die(d1, d2, mode):
    """Итог к20 при ▲/▼; None — кость не вписана."""
    if d1 is None or not 1 <= d1 <= 20:
        return None
    if mode not in ("adv", "dis"):
        return d1
    if d2 is None or not 1 <= d2 <= 20:
        return None
    return max(d1, d2) if mode == "adv" else min(d1, d2)


def install(a):
    app, get_db = a.app, a.get_db

    def on(cid):
        return bool(a.combat_rules_of(cid).get("disarm"))

    def row_of(cid):
        return get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()

    def dropped(cb):
        try:
            lst = json.loads(cb["extra"] or "{}").get("dropped") if cb else None
        except (TypeError, ValueError):
            lst = None
        lst = [e for e in lst or [] if isinstance(e, dict) and e.get("id")]
        ids = [e["item"] for e in lst if e.get("item")]
        if ids:                                 # вещь героя убрали с листа, пока она лежала: поднимать нечего
            have = {r["id"] for r in get_db().execute(f"SELECT id FROM items WHERE id IN ({','.join('?' * len(ids))})", ids)}
            lst = [e for e in lst if not e.get("item") or e["item"] in have]
        return lst

    def save_dropped(cid, lst):
        cb = row_of(cid)
        if cb is None:
            return
        ex = json.loads(cb["extra"] or "{}")
        ex["dropped"] = lst
        get_db().execute("UPDATE combats SET extra = ? WHERE id = ?", (json.dumps(ex, ensure_ascii=False), cb["id"]))

    def weapons(cid, akey):
        """Чем можно выбить: атаки оружием (не заклинанием и не приёмы без оружия)."""
        opts = a.actor_options(akey, cid)
        spells = {f"src-monster={i}" for i, act in enumerate(opts.get("monster_actions") or [], 1)
                  if "атака заклинанием" in (act.get("hint") or "").lower()}
        return [{"sel": s["sel"], "name": s["name"], "bonus": CR.fmt(s["bonus"])} for s in a.attack_sources(akey, cid)
                if s.get("weapon") and s["sel"] not in spells]

    def held(cid, tkey):
        """Что цель держит: у героя — оружие с отметкой «в руках», у существа — оружие из статблока. Без уже выпавшего."""
        c = a.combat_creature(tkey, cid)
        lost = [e for e in dropped(row_of(cid)) if e["from"] == tkey]
        out = []
        if c and c["kind"] == "pc":
            gone = {e.get("item") for e in lost}
            for i in a.load_items(c["ch"]["id"]):
                if i["kind"] == "weapon" and i["qty"] > 0 and i["data"].get("equipped") and i["id"] not in gone:
                    out.append({"id": f"item:{i['id']}", "name": i["name"], "two": "two_handed" in (i["data"].get("props") or [])})
        elif c and c.get("mon"):
            gone = {e["name"].lower() for e in lost}
            for act in c["mon"].get("actions") or []:
                w = weapon_of(act.get("n"))
                if w and w["name"].lower() not in gone and w["name"] not in [x["name"] for x in out]:
                    out.append({"id": f"act:{w['id']}", "name": w["name"], "two": "two_handed" in (w.get("props") or [])})
        return out

    def can_see_held(tkey):
        """Оружие цели перечисляем Мастеру и хозяину цели: статблок и чужой инвентарь игроку не показываются."""
        if a.is_admin():
            return True
        kind, _, ref = tkey.partition(":")
        ch = a.get_character(int(ref)) if kind == "pc" and ref.isdigit() else None
        return bool(ch and ch["owner_id"] == a.current_user()["id"])

    def setup(cid, akey, tkey, sel, thrown=False, own=None):
        """Бросок нападающего: бонус атаки и причины ▲/▼. own — бонус, вписанный от руки (у существа нет атак на сайте)."""
        att, tgt = a.combat_creature(akey, cid), a.combat_creature(tkey, cid)
        if not att or not tgt or akey == tkey:
            return None
        if sel:
            if sel not in [w["sel"] for w in weapons(cid, akey)]:
                return None
            s = a.attack_setup(cid, akey, tkey, sel, thrown)
            if s is None:
                return None
            bonus, reasons, name = s["src"]["bonus"], list(s["reasons"]), s["src"]["name"]
            if att["kind"] == "pc":            # «−5 к попаданию, +10 к урону» — выбор атаки ради урона, здесь урона нет
                bonus += 5 * sum(1 for t in CR.toggles_for(att["calc"], s["src"], att["st"].get("toggles"))
                                 if t["key"] in ("gwm", "ss") and t["on"] and t["ok"])
            thrown_ok = bool(s["src"].get("thrown"))
        elif own is not None and not weapons(cid, akey):
            bonus, name, thrown_ok = own, "", False
            reasons = CR.attack_reasons(att["conds"], att["st"]["exhaustion"], tgt["conds"], True, False, att["marks"], tgt["marks"], tkey,
                                        a.field_pair(cid, akey, tkey))
        else:
            return None
        reasons.append(CR.R(TWO, "dis", "цель держит предмет двумя руками", on=False))
        mode, why = size_mode(a.size_of_creature(att), a.size_of_creature(tgt))
        return {"att": att, "tgt": tgt, "bonus": bonus, "name": name, "reasons": reasons, "thrown_ok": thrown_ok, "t_mode": mode, "t_why": why}

    def num(f, key):
        v = (f.get(key) or "").strip()
        return int(v) if v.lstrip("-").isdigit() else None

    def info(cid, akey, tkey, args):
        """Окну «Действие»: бонус атаки, причины, что у цели в руках и как бросает цель (последнее — Мастеру)."""
        if not on(cid):
            return None
        s = setup(cid, akey, tkey, args.get("src", ""), args.get("thrown") == "1", num(args, "bonus"))
        if s is None:
            return None
        out = {"a_bonus": s["bonus"], "reasons": s["reasons"], "thrown_ok": s["thrown_ok"], "target": s["tgt"]["name"], "warn": "", "hold": []}
        if can_see_held(tkey):
            out["hold"] = held(cid, tkey)
        if a.is_admin():
            out.update(t_ath=a.skill_of_creature(s["tgt"], "athletics"), t_acr=a.skill_of_creature(s["tgt"], "acrobatics"),
                       t_mode=s["t_mode"], t_why=s["t_why"])
        return out

    def picked(f):
        """Отмеченные причины ▲/▼; None — окно их не показывало, берутся как есть."""
        return set(f.getlist("ct_r")) if f.get("ct_r_set") else None

    def attempt(cid, akey, f):
        """Разобрать форму: (попытка, ошибка). Зовётся до записи действия, чтобы не потратить ход впустую."""
        if not on(cid):
            return None, "«Выбить оружие» выключено в настройках кампании."
        if row_of(cid) is None:
            return None, "«Выбить оружие» работает только в бою."
        s = setup(cid, akey, f.get("ct_target", ""), f.get("dis_src", ""), f.get("dis_thrown") == "1", num(f, "dis_bonus"))
        if s is None:
            return None, "Выберите, чем выбивать и у кого."
        mode, mode_text = CR.mode_of(s["reasons"], picked(f))
        d = pick_die(num(f, "ct_d1"), num(f, "ct_d2"), mode)
        if d is None:
            return None, "Впишите оба к20 своей атаки." if mode in ("adv", "dis") else "Впишите, что выпало на к20 вашей атаки."
        extra = max(-20, min(40, num(f, "ct_extra") or 0))
        item = " ".join((f.get("dis_item") or "").split())[:40]
        hold = next((h for h in held(cid, f["ct_target"]) if h["id"] == f.get("dis_hold")), None) if can_see_held(f["ct_target"]) else None
        return {"a_total": d + s["bonus"] + extra, "item": hold["name"] if hold else item, "hold": hold["id"] if hold else "",
                "mode": mode_text, "t_mode": s["t_mode"], "t_why": s["t_why"], "used": picked(f),
                "reasons": [r["id"] for r in s["reasons"] if (r["on"] if picked(f) is None else r["id"] in picked(f))]}, ""

    def drop(cid, tkey, pub, hold, item, snap):
        """Предмет падает: запись в «На земле»; оружие героя снимается с рук. Возвращает его название."""
        h = next((x for x in held(cid, tkey) if x["id"] == hold), None)
        name = h["name"] if h else (item[:1].upper() + item[1:] if item else "Оружие")
        iid = int(hold[5:]) if h and hold.startswith("item:") else None
        snap.combat(cid)
        if iid:
            snap.item(iid)
            row = get_db().execute("SELECT * FROM items WHERE id = ?", (iid,)).fetchone()
            if row["qty"] == 1:                 # из связки (кинжалы ×3) падает один, остальные под рукой
                equip(row, False)
        save_dropped(cid, dropped(row_of(cid)) + [{"id": secrets.token_hex(4), "name": name, "item": iid, "from": tkey, "from_name": pub,
                                                   "spot": a.vtt_spot(cid, tkey) if getattr(a, "vtt_spot", None) else None}])
        return name

    def equip(row, value):
        d = json.loads(row["data"] or "{}")
        d["equipped"] = value
        get_db().execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), row["id"]))

    def finish(cid, att_name, tkey, pub, a_total, t_total, hold, item, snap):
        """Итог состязания: строка для лога; успех — предмет на земле."""
        who = att_name + " " if att_name else ""
        if a_total <= t_total:                  # при равенстве всё остаётся как было
            return f"{who}выбивает оружие, цель — {pub}: {a_total} против {t_total} — не вышло"
        return f"{who}выбивает оружие, цель — {pub}: {a_total} против {t_total} — «{drop(cid, tkey, pub, hold, item, snap)}» на земле"

    a.disarm_on, a.disarm_info, a.disarm_attempt, a.disarm_finish, a.disarm_held = on, info, attempt, finish, held
    app.jinja_env.globals["disarm_on"] = on
    app.jinja_env.globals["disarm_weapons"] = weapons

    def live_item(cid, p):
        """Окну состязания: как бросает цель и что у неё в руках (список — Мастеру и хозяину цели)."""
        d = p.get("dis") or {}
        out = {"adv": d.get("t_mode", ""), "adv_why": d.get("t_why", ""), "item": d.get("item", "")}
        if not d.get("hold") and can_see_held(p.get("target", "")):
            out["hold"] = held(cid, p.get("target", ""))
        return out

    a.disarm_live = live_item

    # ---------------- «На земле» ----------------
    def carrier(entries, e):
        """Кто унёс предмет: участник боя, если он ещё на ногах; иначе None — предмет снова на земле."""
        return next((x for x in entries if x["akey"] == e.get("holder") and not x.get("fallen")), None) if e.get("holder") else None

    def ground(cid, cb, entries):
        """Для карточки боя: предметы, чьи они, у кого сейчас, сколько до них и кто из участников смотрящего может поднять."""
        takers = [{"akey": x["akey"], "name": x["name"]} for x in entries if x.get("can_act") and not x.get("fallen") and not x.get("lair")]
        out = []
        for e in dropped(cb):
            who = carrier(entries, e)
            mine = [dict(t, ft=a.vtt_spot_ft(cid, t["akey"], e.get("spot")) if getattr(a, "vtt_spot_ft", None) and not who else None) for t in takers]
            owner = next((x["name"] for x in entries if x["akey"] == e["from"]), "")
            out.append({"id": e["id"], "name": e["name"], "owner": owner, "holder": who["name"] if who else "", "takers": [] if who else mine,
                        "taken": bool(who), "was": e["from"]})
        return out

    a.ground_items = ground

    def lying(cid):
        """Что лежит на земле прямо сейчас (унесённое не в счёт): панели хода и полю."""
        lst = dropped(row_of(cid))
        entries = a.combat_state(cid)["entries"] if any(e.get("holder") for e in lst) else []
        return [e for e in lst if not carrier(entries, e)]

    def reach(cid, akey, lst):
        """Предметы с расстоянием от участника: [{id, name, ft}]; ближние — первыми."""
        out = [{"id": e["id"], "name": e["name"], "ft": a.vtt_spot_ft(cid, akey, e.get("spot")) if getattr(a, "vtt_spot_ft", None) else None} for e in lst]
        return sorted(out, key=lambda x: (x["ft"] is None, x["ft"] or 0))

    a.ground_lying, a.ground_reach = lying, reach

    def ft_text(ft):
        return "" if ft is None else "у ваших ног" if ft == 0 else f"{ft}\u00a0фт. от\u00a0вас"

    def panel_items(cid, akey):
        """Панели «Мой ход»: подобрать можно прямо с неё, и на поле, и на любой странице."""
        return [{"name": f"Подобрать: {e['name']}", "sub": " · ".join(x for x in ("без действия", ft_text(e["ft"])) if x), "ok": True, "why": "",
                 "post": {"url": url_for("ground_item", cid=cid), "id": e["id"], "who": akey}} for e in reach(cid, akey, lying(cid))]

    a.ground_panel = panel_items
    app.jinja_env.globals["ground_ft"] = ft_text
    def left(cid, cb):
        """Конец боя: строка лога о том, что осталось лежать."""
        lst = [f"{e['name']} ({e['from_name']})" for e in dropped(cb)]
        return ["После боя остались лежать: " + ", ".join(lst)] if lst else []

    a.ground_left = left

    def give(row, name, ch, snap):
        """Предмет оказывается у героя ch: своя вещь — снова в руках, чужая — переходит, враж. оружие — новый предмет."""
        db = get_db()
        if row is not None and row["owner_id"] == ch["id"]:
            snap.item(row["id"])
            equip(row, True)
            return
        if row is not None:
            snap.item(row["id"])
            data = json.loads(row["data"] or "{}")
            kind, weight = row["kind"], row["weight"]
            if row["qty"] == 1:
                db.execute("DELETE FROM items WHERE id = ?", (row["id"],))
            else:
                db.execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (row["id"],))
            data.update(attuned=False)
            name = row["name"]
        else:
            form = INV.catalog_form(name) or {"name": name, "kind": "weapon"}
            name, kind, _, weight, data = INV.clean_item(MultiDict(form))
        data["equipped"] = True
        if data.get("srd") in INV.WEAPONS:
            data["proficient"] = INV.proficient_with(data["srd"], ch["calc"])
        sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                         " VALUES ('pc', ?, ?, ?, 1, ?, ?, ?, ?)",
                         (ch["id"], name, kind, weight, json.dumps(data, ensure_ascii=False), sort, a.now())).lastrowid
        snap._add(f"item:{iid}", None)          # отмена = убрать добавленный предмет

    @app.route("/campaign/<int:cid>/ground", methods=["POST"])
    @a.login_required
    def ground_item(cid):
        """«Подобрать» (who — кто поднимает) или «Выронил» (op=drop — Мастер возвращает на землю унесённое)."""
        c = a.get_campaign(cid)
        db = get_db()

        def back(text, ok=True):                # с поля и панели хода — ответ словами, из карточки боя — назад к бою
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": ok, "text": text, "error": "" if ok else text}
            return a.combat_back(cid)

        db.execute("BEGIN IMMEDIATE")
        lst = dropped(row_of(cid))
        e = next((x for x in lst if x["id"] == request.form.get("id")), None)
        if e is None:
            return back("Предмет уже подобрали.", False)
        who = request.form.get("who", "")
        entries = a.combat_state(cid)["entries"]
        snap = a.Snapshot().combat(cid)
        if request.form.get("op") == "drop":
            if not a.is_admin():
                abort(403)
            e.pop("holder", None)
            save_dropped(cid, lst)
            a.log_event(cid, f"«{e['name']}» снова на земле", kind="action", undo=snap.dump())
            db.commit()
            return back(f"«{e['name']}» снова на земле")
        if not a.can_act_key(who, c):
            abort(403)
        taker = next((x for x in entries if x["akey"] == who and not x.get("fallen")), None)
        if taker is None or carrier(entries, e):
            return back("Предмет уже подобрали." if taker else "Поднять его сейчас нельзя.", False)
        pub = a.combat_public_name(cid, a.combat_creature(who, cid)) or "Кто-то"
        kind, _, ref = who.partition(":")
        rest = [x for x in lst if x["id"] != e["id"]]
        row = db.execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND qty > 0", (e["item"],)).fetchone() if e.get("item") else None
        if kind == "pc":
            ch = a.get_character(int(ref))
            snap.char(ch["id"])
            give(row, e["name"], ch, snap)
            a.save_char_state(ch["id"], a.load_char_state(ch["id"]))
            save_dropped(cid, rest)
        elif who == e["from"]:
            save_dropped(cid, rest)             # своё оружие снова в руках
        else:
            e["holder"] = who                   # унёс враг или спутник: вещь видна у него, а с листа героя не пропадает
            save_dropped(cid, lst)
        a.log_event(cid, f"{pub}: подбирает «{e['name']}»", kind="action", undo=snap.dump())
        db.commit()
        return back(f"«{e['name']}» в руках")

    def warn_attack(cid, akey, sel):
        """Предупреждение окну «Действие»: этим оружием сейчас не ударить — оно на земле или его унесли."""
        mine = [e for e in dropped(row_of(cid)) if e["from"] == akey]
        if not mine or not sel:
            return ""
        e = None
        if sel.startswith("src-weapon=") and sel[11:].isdigit():
            row = get_db().execute("SELECT qty FROM items WHERE id = ?", (int(sel[11:]),)).fetchone()
            e = next((x for x in mine if x.get("item") == int(sel[11:])), None) if row and row["qty"] == 1 else None
        elif sel.startswith("src-monster="):
            src = next((s for s in a.attack_sources(akey, cid) if s["sel"] == sel), None)
            w = weapon_of(src["name"]) if src else None
            e = next((x for x in mine if w and x["name"].lower() == w["name"].lower()), None)
        return f"Оружие выбито из рук: «{e['name']}». Сначала подберите его: в панели хода или в карточке боя, в списке «На земле»." if e else ""

    a.disarm_warn, a.disarm_weapon_of = warn_attack, weapon_of
