"""«Пометка» (Руководство Мастера, гл. 9): рукопашная атака помечает цель до конца следующего хода атаковавшего.

Помеченный уходит из досягаемости — атаковавший бьёт вслед: атака по возможности с преимуществом, реакция не тратится. Нельзя,
если реакции ему запрещены (недееспособен, «Массивный урон»), если цель взяла «Отход» и чаще одного раза за ход.
Настройка кампании, по умолчанию выключена (mark), mark_who — кто помечает: только герои или и враги.

Как устроено: переключатель «Пометить цель» стоит в окне броска атаки (static/attack.js) и кладёт цели метку вида marked. На поле
сайт сам видит выход из досягаемости (turntables/vtt_play.py): перед ходом фишки спрашивает Мастера, у игрока — двигает сразу.
Без поля Мастер нажимает на метке «Отходит». Дальше у атаковавшего открывается окно «Огр уходит!» (combats.events, тип markhit,
static/live.js), «Ударить» ведёт в окно «Действие» с параметром mh — номером этого вопроса.
Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re
import secrets

from flask import abort, request

from turntables import combat_rules as CR
from turntables import marks as M

INCAP = {"incapacitated", "stunned", "paralyzed", "unconscious", "petrified"}


def install(a):
    app, get_db = a.app, a.get_db

    def allowed(cid, akey):
        r = a.combat_rules_of(cid)
        return bool(r["mark"] and (akey.startswith("pc:") or r["mark_who"] == "all"))

    def option(cid, akey, melee):
        """Переключатель «Пометить цель» для окна атаки: {"on"} или None. У врагов выключен, пока Мастер не нажмёт сам."""
        return {"on": akey.startswith("pc:")} if melee and allowed(cid, akey) and a.combat_row_of(cid, akey)[1] is not None else None

    def pub_name(cid, key):
        cr = a.combat_creature(key, cid)
        return a.combat_public_name(cid, cr) or "кто-то" if cr else "кто-то"

    def put(cid, akey, a_cb, t_st):
        """Положить метку в состояние цели. Удар в свой ход — до конца следующего, вслед или реакцией — до конца ближайшего своего."""
        M.add(t_st, "marked", f"Помечен: {pub_name(cid, akey)}", src=akey, src_name=pub_name(cid, akey), sp="marked",
              until={"who": f"cb:{a_cb}", "when": "end", "skip": 1 if a.combat_own_turn(cid, a_cb) else 0})

    def from_roll(cid, akey, tkey, melee):
        """Из броска атаки: пометить можно и промахнувшись — важно, что рукопашная атака была."""
        row = a.combat_row_of(cid, akey)[1]
        if not melee or row is None or not allowed(cid, akey):
            return
        subj = a.subject_by_key(tkey, cid, a.Snapshot())
        if subj:
            put(cid, akey, row["id"], subj[0])
            subj[2]()

    a.mark_option, a.mark_put, a.mark_from_roll, a.mark_pub = option, put, from_roll, pub_name

    # ---------------- удар вслед ----------------
    def econ_of(row):
        try:
            return json.loads(row["econ"] or "{}")
        except (TypeError, ValueError):
            return {}

    def why_not(cid, akey, tkey):
        """Почему помеченного нельзя ударить вслед — или ''."""
        cb, row = a.combat_row_of(cid, akey)
        cr = a.combat_creature(akey, cid)
        if row is None or cr is None or a.defeated_info(row) is not None or set(cr["conds"]) & INCAP or cr["st"]["hp"] == 0:
            return "не может действовать"
        ban = a.reaction_ban(akey)
        if ban:
            return f"реакций нет ({ban})"
        if (econ_of(row).get("mark") or {}).get("t") == a.combat_turn_key(cb):
            return "уже бил вслед в этот ход"
        if any(m["k"] == "disengage" for m in a.creature_state(tkey).get("marks") or []):
            return "цель взяла «Отход»"
        return ""

    def hunters(cid, tkey):
        """Кто пометил это существо: [(ключ, имя, почему не может ударить вслед или '')]."""
        if not a.combat_rules_of(cid)["mark"]:
            return []
        out = []
        for m in a.creature_state(tkey).get("marks") or []:
            if m["k"] == "marked" and m.get("src") and a.combat_row_of(cid, m["src"])[1] is not None:
                cr = a.combat_creature(m["src"], cid)
                out.append((m["src"], cr["name"] if cr else m.get("src_name", ""), why_not(cid, m["src"], tkey)))
        return out

    def ask(cid, akey, tkey):
        """Открыть атаковавшему окно «Огр уходит!» — вопрос среди ждущих бросков боя."""
        db = get_db()
        cb, row = a.combat_row_of(cid, akey)
        prompts = a.combat_prompts(cb)
        if any(p["type"] == "markhit" and p["actor"] == akey and p["target"] == tkey and not p.get("aoo") for p in prompts):
            return
        prompts.append({"id": secrets.token_hex(4), "type": "markhit", "cb": row["id"], "actor": akey, "target": tkey,
                        "target_name": pub_name(cid, tkey), "turn": a.combat_turn_key(cb)})
        db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))
        a.log_event(cid, f"{pub_name(cid, tkey)} уходит из досягаемости: {pub_name(cid, akey)} бьёт вслед", kind="combat")

    a.mark_hunters, a.mark_ask = hunters, ask

    def strike(cid, akey, mh, done=False):
        """Удар вслед идёт: вопрос mh снят, раз в ход отмечен. True — это он (и при броске, и при записи урона: тогда done)."""
        cb, row = a.combat_row_of(cid, akey)
        if row is None or not re.fullmatch(r"[0-9a-f]{8}", mh or ""):
            return False
        econ, prompts = econ_of(row), a.combat_prompts(cb)
        if (econ.get("mark") or {}).get("id") != mh and \
                not any(p["id"] == mh and p["type"] == "markhit" and p["actor"] == akey and not p.get("aoo") for p in prompts):
            return False
        db = get_db()
        econ["mark"] = {"t": a.combat_turn_key(cb), "id": "" if done else mh}
        db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps([p for p in prompts if p["id"] != mh], ensure_ascii=False), cb["id"]))
        return True

    def pending(cid, akey, mh):
        """Действует ли ещё вопрос mh (или его удар уже идёт) — для причины преимущества и окна «Действие»; → ключ цели или ''."""
        cb, row = a.combat_row_of(cid, akey)
        if row is None or not mh:
            return ""
        p = next((p for p in a.combat_prompts(cb) if p["id"] == mh and p["type"] == "markhit" and p["actor"] == akey and not p.get("aoo")), None)
        return p["target"] if p else "-" if (econ_of(row).get("mark") or {}).get("id") == mh else ""

    def reasons(cid, akey, mh, melee):
        """Причина преимущества для окна атаки."""
        return [CR.R("marked", "adv", "удар вслед: цель помечена")] if melee and pending(cid, akey, mh) else []

    a.mark_strike, a.mark_pending, a.mark_reasons = strike, pending, reasons

    def pick(cid, akey):
        """Чем бить вслед: чем бил в прошлый раз, если это рукопашная атака, иначе — первая рукопашная из списка."""
        melee = [s["sel"] for s in a.attack_sources(akey, cid) if s["melee"]]
        last = get_db().execute("SELECT data FROM last_actions WHERE campaign_id = ? AND actor = ?", (cid, akey)).fetchone()
        sel = json.loads(last["data"] or "{}").get("src_sel") if last else ""
        return sel if sel in melee else next(iter(melee), "")

    def live_item(cid, p):
        """Окно «Огр уходит!» (static/live.js, тип markhit). Мастеру чужое окно само не открывается: игрок ответит на своём телефоне."""
        hero = p["actor"].startswith("pc:")
        return {"url": a.url_for("mark_answer", cid=cid), "target": p["target_name"], "hero": hero, "quiet": a.is_admin() and hero, "aoo": bool(p.get("aoo")), "map": p.get("map"), "go": go(cid, p)}

    def go(cid, p, **kw):
        """«Ударить» — окно «Действие» с готовой целью. aoo — обычная атака по возможности с поля (turntables/vtt_aoo.py): тратит реакцию."""
        how = {"econ": "reaction", "ao": p["id"]} if p.get("aoo") else {"econ": "free", "mh": p["id"]}
        return a.url_for("action", cid=cid, actor=p["actor"], ty="attack", t=p["target"], pick=pick(cid, p["actor"]) or None, **how, **kw)

    a.mark_live, a.mark_go = live_item, go

    @app.route("/campaign/<int:cid>/mark/answer", methods=["POST"])
    @a.login_required
    def mark_answer(cid):
        """«Пропустить» в окне удара вслед. «Ударить» сервер узнаёт из самого броска."""
        c = a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        prompts = a.combat_prompts(cb) if cb else []
        p = next((x for x in prompts if x["id"] == request.form.get("pid") and x["type"] == "markhit"), None)
        if p is None:
            return {"ok": True, "gone": True}
        if not a.can_act_key(p["actor"], c):
            abort(403)
        db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps([x for x in prompts if x is not p], ensure_ascii=False), cb["id"]))
        a.log_event(cid, f"{pub_name(cid, p['actor'])} не бьёт вслед", kind="combat")
        a.bump(cid)
        a.vtt_aoo_after(cid)                 # фишка на поле ждала ответа — идёт дальше
        db.commit()
        return {"ok": True}

    @app.route("/campaign/<int:cid>/mark/leave", methods=["POST"])
    @a.admin_required
    def mark_leave(cid):
        """«Отходит» на метке: боя на поле нет, выход из досягаемости отмечает Мастер. key — помеченный, by — кто пометил."""
        a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        key, by = request.form.get("key", ""), request.form.get("by", "")
        h = next((x for x in hunters(cid, key) if x[0] == by), None)
        if h is None:
            return {"ok": False, "error": "Метки уже нет."}, 409
        if h[2]:
            return {"ok": False, "error": f"{h[1]}: удара вслед нет, {h[2]}."}, 409
        ask(cid, by, key)
        a.bump(cid)
        db.commit()
        return {"ok": True}
