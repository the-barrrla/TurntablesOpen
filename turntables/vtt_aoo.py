"""Поле: атака по возможности останавливает фишку. Существо выходит из досягаемости врага — фишка встаёт на последней клетке,
где её ещё достают, а у того, кто может ударить, открывается окно «Торин уходит!»: «Ударить» или «Пропустить». Все ответили — фишка
сама идёт дальше тем же путём; упала или ход кончился — остаётся на месте.

Вопрос — то же окно, что у «Пометки» (turntables/marking.py, combats.events, тип markhit), с признаком aoo: реакция тратится, преимущества нет.
Остаток пути ждёт в vtt_requests (kind = 'aoo'); фишку сдвинули руками или отменили ход — ожидание сгорает.
Враг, которого игроки не видят, фишку не останавливает: остановка выдала бы засаду. О нём, как и раньше, узнаёт только Мастер.

  K.aoo_stop(...)  — где фишка остановится и кто может ударить;
  K.aoo_hold(...)  — запомнить остаток пути и спросить;
  K.aoo_scan(m, c) — все ли ответили; тогда фишка идёт дальше (зовётся перед каждым ответом поля);
  K.aoo_view(...)  — что показать на поле: Мастеру — кого ждём и кнопки, хозяину фишки — кого ждём.
Подключается из turntables/vtt.py: install(a, K).
"""
import json
import secrets
import time

from flask import request, url_for
from werkzeug.datastructures import MultiDict


def jload(s, default=None):
    try:
        return json.loads(s or "")
    except (ValueError, TypeError):
        return {} if default is None else default


def install(a, K):
    app, get_db = a.app, a.get_db

    def combat(cid):
        return get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()

    def holds(cid):
        return get_db().execute("SELECT r.* FROM vtt_requests r JOIN campaign_maps f ON f.id = r.map_id WHERE f.campaign_id = ? AND r.kind = 'aoo' AND r.status = 'wait'", (cid,)).fetchall()

    def put_prompts(cb, prompts):
        get_db().execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))

    def sentinel(key):
        """Черта «Страж»: «Отход» от него не спасает, а попадание останавливает."""
        return key.startswith("pc:") and any("sentinel" in (ch["calc"].get("feat_ids") or []) for ch in a.load_characters("c.id = ?", (int(key[3:]),)))

    def hero(o, info):
        """Фишкой отвечает игрок: герой или его спутник."""
        return o["actor"].startswith("pc:") or (info.get(o["actor"]) or {}).get("owner") is not None

    def stop_at(m, c, t, cells, info, marked=(), skip=(), dis=False, gone=None):
        """(номер клетки, где фишка встанет; [(фишка врага, 'aoo' | 'mark')]) или None. marked — кто бьёт вслед помеченному, skip — уже ответили,
        dis — был «Отход»; gone — кто достаёт в последний раз, если это не путь, а подъём (vtt_high.py)."""
        if t["hidden"] or not K.visible(t, m, "pl"):
            return None
        on, got = K.aoo_on(c), []
        for o, i in K.leaving_at(m, t, cells, info) if gone is None else gone:
            if o["id"] in skip or o["hidden"] or not K.visible(o, m, "pl") or not (info.get(o["actor"]) or {}).get("cb"):
                continue
            if o["actor"] in marked:
                got.append((i, o, "mark"))
            elif (on == "all" or on == "gm" and not hero(o, info)) and not K.reaction_spent(o, info) and (not dis or sentinel(o["actor"])):
                got.append((i, o, "aoo"))
        if not got:
            return None
        first = min(g[0] for g in got)
        return first, [(o, k) for i, o, k in got if i == first]

    def hold(m, c, tid, who, rest, to, uid, role, info, skip=(), elev=None):
        """Фишка встала: остаток пути (или высота elev, на которую она поднимается) запомнен, вопросы заданы."""
        db, cid = get_db(), m["campaign_id"]
        t, cb = K.token_rows(m["id"], [tid])[tid], combat(cid)
        asks, turn = [], a.combat_turn_key(cb)
        for o, k in who:
            if k == "mark":
                a.mark_ask(cid, o["actor"], t["actor"])
                p = next(p for p in a.combat_prompts(combat(cid)) if p["type"] == "markhit" and p["actor"] == o["actor"] and p["target"] == t["actor"])
            else:
                prompts = [p for p in a.combat_prompts(combat(cid)) if not (p.get("aoo") and p["actor"] == o["actor"] and p["target"] == t["actor"])]
                p = {"id": secrets.token_hex(4), "type": "markhit", "aoo": 1, "cb": info[o["actor"]]["cb"], "actor": o["actor"], "target": t["actor"],
                     "target_name": a.mark_pub(cid, t["actor"]), "turn": turn, "map": m["id"]}
                put_prompts(cb, prompts + [p])
            asks.append({"pid": p["id"], "t": o["id"], "a": o["actor"], "cb": info[o["actor"]]["cb"], "k": k})
        db.execute("INSERT INTO vtt_requests (map_id, user_id, token_id, kind, data, created_at) VALUES (?, ?, ?, 'aoo', ?, ?)",
                   (m["id"], uid, tid, json.dumps({"x": t["x"], "y": t["y"], "el": t["elev"], "elev": elev, "rest": rest, "to": list(to), "role": role, "asks": asks, "turn": turn,
                                                   "conds": conds(info, t), "skip": sorted({*skip, *(o["id"] for o, _ in who)}), "at": a.now()}, ensure_ascii=False), time.time()))
        if any(k == "aoo" for _, k in who):
            a.log_event(cid, f"{a.mark_pub(cid, t['actor'])} уходит из досягаемости: может ударить " + ", ".join(a.mark_pub(cid, o["actor"]) for o, k in who if k == "aoo"), kind="combat")

    def conds(info, t):
        return sorted(x["k"] for x in ((info.get(t["actor"]) or {}).get("live") or {}).get("conds") or [])

    def last_roll(cid, q, d, actor):
        row = get_db().execute("SELECT data FROM attack_rolls WHERE campaign_id = ? AND actor = ? AND target = ? AND created_at >= ? ORDER BY id DESC LIMIT 1",
                               (cid, q["a"], actor, d["at"])).fetchone()
        return jload(row["data"]) if row else None

    def waits(cid, q, d, actor, pids, info):
        """Ждём ли ещё ответа: вопрос не снят, враг в строю, реакция цела, промаха ещё не было (промах тоже тратит реакцию)."""
        row = get_db().execute("SELECT econ FROM combatants WHERE id = ?", (q["cb"],)).fetchone()
        live = (info.get(q["a"]) or {}).get("live") or {}
        if row is None or live.get("dead") or live.get("down"):
            return False
        econ = jload(row["econ"])
        if q["pid"] not in pids and not (q["k"] == "mark" and (econ.get("mark") or {}).get("id") == q["pid"]):
            return False
        if q["k"] == "aoo" and econ.get("reaction"):
            return False
        last = last_roll(cid, q, d, actor)
        if last is None or last.get("hit"):
            return True
        if q["k"] == "aoo":
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(dict(econ, reaction=True)), q["cb"]))
        return False

    def scan(m, c=None):
        """Ответили все — фишка идёт дальше. Вопросы сгоревших ожиданий снимаются."""
        db, cid = get_db(), m["campaign_id"]
        cb = combat(cid)
        prompts = a.combat_prompts(cb) if cb else []
        if not any(p.get("aoo") for p in prompts) and not holds(cid):
            return m
        if not db.in_transaction:                # поле спрашивают сразу несколько экранов: дальше ведёт один
            db.execute("BEGIN IMMEDIATE")
        cb = combat(cid)
        prompts, rows = a.combat_prompts(cb) if cb else [], holds(cid)
        info, pids, keep, ready = K.actors(cid, "gm")["info"], {p["id"] for p in prompts}, set(), []
        for r in rows:
            d = jload(r["data"])
            t = db.execute("SELECT * FROM vtt_tokens WHERE id = ?", (r["token_id"],)).fetchone()
            live = ((info.get(t["actor"]) or {}).get("live") or {}) if t is not None else {}
            alive = t is not None and (t["x"], t["y"], t["elev"]) == (d["x"], d["y"], d.get("el", t["elev"])) and cb is not None and a.combat_turn_key(cb) == d["turn"] \
                and not live.get("dead") and not live.get("down")
            left = [q for q in d["asks"] if waits(cid, q, d, t["actor"], pids, info)] if alive else []
            keep.update(q["pid"] for q in left)
            if not left:
                ready.append((r, d, t if alive else None, info))
        gone = [p for p in prompts if p.get("aoo") and p["id"] not in keep]
        if gone:
            put_prompts(cb, [p for p in prompts if p not in gone])
            a.bump(cid)
        for r, d, t, info in ready:
            db.execute("UPDATE vtt_requests SET status = 'done' WHERE id = ?", (r["id"],))
            if t is not None:
                go(r, d, t, info)
        db.commit()
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    def go(r, d, t, info):
        """Остаток пути — обычным ходом того же, кто вёл фишку: со стенами, ловушками и следующим врагом на пути.
        Удар оставил на существе новое состояние (сбит с ног, схвачен) или бил «Страж» — фишка стоит, дальше решает хозяин."""
        db = get_db()
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (r["map_id"],)).fetchone()
        new = [x["n"] for x in ((info.get(t["actor"]) or {}).get("live") or {}).get("conds") or [] if x["k"] not in d["conds"]]
        if any((last_roll(m["campaign_id"], q, d, t["actor"]) or {}).get("hit") and sentinel(q["a"]) for q in d["asks"]):
            new.insert(0, "«Страж»: скорость 0")
        if new:
            K.write_op(m, "note", [], label=f"⚠ {K.token_name(t)}: дальше не идёт. {', '.join(new)}")
            return
        c = db.execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        res = K.climb(m, c, d["role"], t, d["elev"], r["user_id"], d["skip"], inner=True) if d.get("elev") is not None else K.walk(m, c, d["role"], MultiDict({"to": json.dumps({r["token_id"]: d["to"]}), "path": json.dumps(d["rest"]), "mark": "go"}), r["user_id"], d["skip"])
        if isinstance(res, tuple):
            K.write_op(m, "note", [], label=f"⚠ {K.token_name(t)}: дальше не прошёл. {res[0].get('error', '')}")

    def view(m, c, role, uid):
        """Ожидания для поля: Мастеру — с кнопками, хозяину фишки — кого ждём. Остальным — ничего."""
        db, cid, out = get_db(), m["campaign_id"], []
        rows = db.execute("SELECT * FROM vtt_requests WHERE map_id = ? AND kind = 'aoo' AND status = 'wait' ORDER BY id", (m["id"],)).fetchall() if role != "tv" else []
        if not rows:
            return out
        prompts, info = {p["id"]: p for p in a.combat_prompts(combat(cid)) if combat(cid)}, K.actors(cid, role)["info"]
        for r in rows:
            d = jload(r["data"])
            t = K.token_rows(m["id"], [r["token_id"]]).get(r["token_id"])
            if t is None or role != "gm" and (info.get(t["actor"]) or {}).get("owner") != uid and r["user_id"] != uid:
                continue
            toks = K.token_rows(m["id"], [q["t"] for q in d["asks"]])
            asks = []
            for q in d["asks"]:
                p, o = prompts.get(q["pid"]), toks.get(q["t"])
                if p is None or o is None:
                    continue
                x = {"n": K.token_name(o)}
                if role == "gm":
                    x.update(pid=q["pid"], hero=q["a"].startswith("pc:"), go=a.mark_go(cid, p, next=url_for("campaign_map", cid=cid, f=m["id"])))
                asks.append(x)
            if asks:
                out.append({"id": r["id"], "token": t["id"], "name": K.token_name(t), "x": d["to"][0], "y": d["to"][1], "asks": asks})
        return out

    @app.route("/map/<int:mid>/aoo", methods=["POST"])
    @a.login_required
    def vtt_aoo(mid):
        """Мастер отвечает с поля: skip — этот не бьёт (pid), go — никто не бьёт (id), stop — фишка остаётся (id)."""
        m, c = K.gm_field(mid)
        db, f = get_db(), request.form
        db.execute("BEGIN IMMEDIATE")
        act, cb = f.get("action"), combat(m["campaign_id"])
        r = db.execute("SELECT * FROM vtt_requests WHERE id = ? AND map_id = ? AND kind = 'aoo' AND status = 'wait'", (f.get("id", type=int), mid)).fetchone()
        pids = {q["pid"] for q in jload(r["data"])["asks"]} if r is not None else set()
        if act == "skip":
            pids &= {f.get("pid", "")}
        if act == "stop" and r is not None:
            db.execute("UPDATE vtt_requests SET status = 'no' WHERE id = ?", (r["id"],))
        if cb and pids:
            put_prompts(cb, [p for p in a.combat_prompts(cb) if p["id"] not in pids])
            a.bump(m["campaign_id"])
        K.write_op(m, "req", [], label="")
        scan(m)
        return K.done(m, c, f.get("since", type=int))

    K.aoo_stop, K.aoo_hold, K.aoo_scan, K.aoo_view = stop_at, hold, scan, view

    def after(cid):
        """Ответ пришёл не с поля (телефон игрока, «Отряд»): фишка идёт дальше сразу, не дожидаясь опроса поля."""
        r = next(iter(holds(cid)), None)
        if r is not None:
            scan(get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (r["map_id"],)).fetchone())

    a.vtt_aoo_after = after
