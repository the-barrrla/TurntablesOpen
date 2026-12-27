"""«Знамение» школы Прорицания: число, выпавшее после долгого отдыха, встаёт вместо к20.

Числа вписывают в окне «Что дал отдых» (turntables/rest_choices.py), лежат они в st["daily"]["portent"] = [[18, 0], [3, "7:2-1"]]:
выпавшее и потрачено ли (в бою — в какой ход, «Знамение» бывает раз в ход). Подставить число можно тремя путями:
- свой бросок прорицателя — кнопка «Знамение: 18» в любом окне броска (static/roll-extras.js);
- бросок врага, НПС или союзника у Мастера — те же кнопки в окне атаки, спасброска и в таблице спасбросков по области;
- прорицатель сам кладёт число на существо из окна «Действие» (метка «Знамение: 3») — кнопка появится в окне его следующего броска.
Чужие числа другой игрок не видит: решает прорицатель.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json

from flask import abort, g, request

from turntables import marks as M

KEY = "portent"


def left(st):
    """Нетраченные числа: [(номер, выпавшее)]."""
    return [(i, v) for i, (v, used) in enumerate(st["daily"].get(KEY) or []) if not used]


def install(a):
    app, get_db = a.app, a.get_db

    def stamp(cid):
        """Чей сейчас ход — «бой:раунд-ход»; вне боя пусто."""
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        return f"{cb['id']}:{a.combat_turn_key(cb)}" if cb else ""

    def spent_now(cid, st):
        now = stamp(cid)
        return bool(now) and any(used == now for _, used in st["daily"].get(KEY) or [])

    def spend_number(cid, st, i, pay=True):
        """Потратить число i: проверки «ещё есть» и «раз в ход», счётчик меньше на одно (pay — его ещё не списало окно). → (выпавшее, ошибка)."""
        n = dict(left(st)).get(i)
        if not st["daily"].get(KEY):
            return None, "Числа «Знамения» ещё не вписаны: они ждут в окне «Что дал отдых»."
        if n is None:
            return None, "Это число уже потрачено."
        if spent_now(cid, st):
            return None, "«Знамение» — раз в ход: в этот ход оно уже было."
        st["daily"][KEY][i][1] = stamp(cid) or 1
        r = next((x for x in st["resources"] if x.get("key") == KEY), None)
        if r and pay:
            r["cur"] = max(0, r["cur"] - 1)
        g.pop("portent_seers", None)
        return n, ""

    def seers(cid):
        """Прорицатели кампании, у которых остались числа: [(id, имя, хозяин, [(номер, выпавшее)])]."""
        cache = g.setdefault("portent_seers", {})
        if cid not in cache:
            cache[cid] = []
            for r in get_db().execute("SELECT c.id, c.name, c.owner_id, s.data FROM characters c JOIN character_state s ON s.character_id = c.id"
                                      " WHERE c.campaign_id = ? AND c.status != 'dead' AND s.data LIKE ? ORDER BY c.name", (cid, f'%"{KEY}": [%')):
                nums = left(a.tracker.normalize(json.loads(r["data"])))
                if nums:
                    cache[cid].append((r["id"], r["name"], r["owner_id"], nums))
        return cache[cid]

    def marks_on(cid, who):
        """Числа, которые прорицатель уже положил на это существо."""
        kind, _, ref = who.partition(":")
        sql = {"pc": "SELECT data AS s FROM character_state WHERE character_id = ?", "npc": "SELECT data AS s FROM npc_state WHERE npc_id = ?",
               "en": "SELECT state AS s FROM combatants WHERE id = ?"}.get(kind)
        row = get_db().execute(sql, (int(ref),)).fetchone() if sql and ref.isdigit() else None
        return [m for m in json.loads(row["s"] or "{}").get("marks") or [] if m.get("k") == KEY and m.get("add")] if row else []

    def offers(cid, who):
        """Что можно подставить в бросок существа who: [{"id", "v", "from"}] — глазами того, кто смотрит."""
        admin, uid = a.is_admin(), (a.current_user() or {"id": None})["id"]
        out = [{"id": "mark:" + m["id"], "v": m["add"], "from": m.get("src_name") or ""} for m in marks_on(cid, who)]
        for sid, name, owner, nums in seers(cid):
            if admin or who == f"pc:{sid}" and owner == uid:
                out += [{"id": f"pc:{sid}:{i}", "v": v, "from": "" if who == f"pc:{sid}" else name} for i, v in nums]
        return out

    def spend(cid, who, what, label=""):
        """Число встаёт вместо к20 существа who: потратить, записать в лог. → (число, ошибка)."""
        snap = a.Snapshot()
        if what.startswith("mark:"):
            subj = a.subject_by_key(who, cid, snap)
            m = M.find(subj[0], what[5:]) if subj else None
            if m is None or m["k"] != KEY:
                return None, "Этого числа уже нет."
            M.remove(subj[0], m["id"])
            subj[2]()
            v, seer = m["add"], m.get("src_name") or "Прорицатель"
        else:
            _, sid, i = (what.split(":") + ["", ""])[:3]
            ch = next(iter(a.load_characters("c.id = ? AND c.campaign_id = ?", (int(sid), cid))), None) if sid.isdigit() and i.isdigit() else None
            if ch is None or not a.can_act_char(ch):
                return None, "Этим числом распоряжается прорицатель."
            snap.char(ch["id"])
            st = a.load_char_state(ch["id"])
            v, err = spend_number(cid, st, int(i))
            if err:
                return None, err
            a.save_char_state(ch["id"], st)
            seer = ch["name"]
        c = a.combat_creature(who, cid)
        name = a.combat_public_name(cid, c) if c else ""
        label = label if who.startswith("pc:") else ""          # чем бьёт враг, знает только Мастер
        tail = f": {label}" if name == seer and label else "" if name in (seer, "") else f". Бросает {name}" + (f": {label}" if label else "")
        a.log_event(cid, f"{seer}: «Знамение», {v} вместо к20{tail}.", kind="check", undo=snap.dump())
        return v, ""

    a.portent_offers, a.portent_spend, a.portent_number, a.portent_seers = offers, spend, spend_number, seers
    app.jinja_env.globals["portents_for"] = offers

    @app.route("/campaign/<int:cid>/portents", methods=["GET", "POST"])
    @a.login_required
    def portents(cid):
        """Числа «Знамения» для окна броска: GET — какие есть, POST what — подставить."""
        c = a.get_campaign(cid)
        who = request.values.get("who", "")
        if not a.can_act_key(who, c):
            abort(403)
        if request.method == "GET":
            return {"ok": True, "fix": offers(cid, who), "watch": bool(seers(cid))}
        v, err = spend(cid, who, request.form.get("what", ""), " ".join((request.form.get("label") or "").split())[:100])
        if err:
            return {"ok": False, "error": err, "fix": offers(cid, who)}, 409
        get_db().commit()
        return {"ok": True, "v": v}
