"""«Контрзаклинание» отменяет чужое заклинание: возвращает хиты, снимает состояния, метки и КД, которые оно успело наложить.

По книге прерывают заклинание, пока его накладывают. На сайте всё записывают чуть позже, поэтому отменить можно последнее
заклинание другой стороны — этого раунда или прошлого, если новый уже начался. Более старые не отменяются.

Как это устроено: действие «Заклинание» в бою запоминает, чем цели отличались до и после него (таблица spell_casts).
Спасброски по области бросают позже — их «Применить» дописывает свои изменения сюда же. Отмена применяет разницу назад к
нынешнему состоянию: чужой урон, полученный после, остаётся. Ячейка и действие заклинателя потрачены, как по правилам.

Подключение: install(app_module) из turntables/combat_plus.py, после group_saves и reactions.
"""
import json

from flask import g, has_request_context

from turntables import dnd_data as D

SCHEMA = """
CREATE TABLE IF NOT EXISTS spell_casts (         -- заклинания этого боя: что они изменили — для «Контрзаклинания»
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    combat_id   INTEGER NOT NULL,
    round       INTEGER NOT NULL,
    actor       TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',      -- {who, name, sid, level, log, gs, diff: {участник: что изменилось}}
    status      TEXT NOT NULL DEFAULT 'live',    -- live | countered
    created_at  TEXT NOT NULL
);
"""
BACK = 1                  # на сколько раундов назад ещё можно отменить


def ident(m):
    """Метка без того, что тикает само: по ней узнаём ту же метку после хода."""
    return json.dumps({k: v for k, v in m.items() if k not in ("rounds", "until", "id", "of", "n")}, sort_keys=True, ensure_ascii=False)


def diff_of(b, a):
    """Чем участник отличается после заклинания: {hp, temp — сколько потерял (меньше нуля — получил), conds, marks, ac, exh, conc, began, fell}."""
    out = {}
    if b["hp"] is not None and a["hp"] is not None and b["hp"] != a["hp"]:
        out["hp"] = b["hp"] - a["hp"]
    if b["temp"] != a["temp"]:
        out["temp"] = b["temp"] - a["temp"]
    was = {c["key"] for c in b["conditions"]}
    out["conds"] = [c["key"] for c in a["conditions"] if c["key"] not in was]
    seen = [ident(m) for m in b["marks"]]
    out["marks"] = [ident(m) for m in a["marks"] if ident(m) not in seen]
    had = {e.get("key") for e in b["ac_effects"]}
    out["ac"] = [e["key"] for e in a["ac_effects"] if e.get("key") not in had]
    if b["exhaustion"] != a["exhaustion"]:
        out["exh"] = a["exhaustion"] - b["exhaustion"]
    bc, ac = b["conc"], a["conc"]
    if bc and not ac:
        out["conc"] = bc                             # потерял концентрацию от этого заклинания
    elif ac and (not bc or bc.get("spell") != ac.get("spell")):
        out["began"] = ac.get("spell")               # заклинатель начал держать это заклинание
    if a["check"] and a["check"] != b["check"]:
        out["check"] = a["check"]
    if b["death"] != a["death"]:
        out["death"] = b["death"]
    return {k: v for k, v in out.items() if v}


def merge(old, new):
    """Изменения заклинания и потом спасбросков по нему — вместе."""
    for key, d in new.items():
        o = old.setdefault(key, {})
        for k, v in d.items():
            o[k] = o.get(k, 0) + v if k in ("hp", "temp", "exh") else o.get(k, []) + [x for x in v if x not in o.get(k, [])] if k in ("conds", "marks", "ac") else o.get(k) or v
    return old


def install(a):
    get_db = a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("spell_casts", "group_saves", "combat_events")       # их строки возвращает «Отменить»

    def look(cid, keys):
        """Снимок участников, по которому считается разница. Снимок отмены действия при этом не трогается."""
        last = getattr(g, "snap_last", None) if has_request_context() else None
        out = {}
        for key in dict.fromkeys(keys):
            s = a.subject_by_key(key, cid, a.Snapshot())
            if s:
                st = s[0]
                out[key] = {"hp": a.tracker.current_hp(st, s[1]), "temp": int(st.get("temp") or 0), "conditions": [dict(c) for c in st["conditions"]],
                            "marks": [dict(m) for m in st.get("marks") or []], "ac_effects": [dict(e) for e in st.get("ac_effects") or []],
                            "exhaustion": st.get("exhaustion") or 0, "conc": dict(st["conc"]) if st.get("conc") else None, "check": st.get("conc_check"),
                            "death": dict(st.get("death") or {})}
        if has_request_context():
            g.snap_last = last
        return out

    def changes(cid, before):
        now = look(cid, before)
        out = {k: diff_of(b, now[k]) for k, b in before.items() if k in now}
        return {k: v for k, v in out.items() if v}

    def remember(cid, cb, actor, who, name, sid, level, before, log_id, gs):
        """Заклинание записано: запомнить, что оно изменило. gs — спасброски по области, которые ещё впереди."""
        data = {"who": who, "name": name, "sid": sid, "level": level, "log": log_id, "gs": gs, "diff": changes(cid, before)}
        get_db().execute("INSERT INTO spell_casts (campaign_id, combat_id, round, actor, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (cid, cb["id"], cb["round"], actor, json.dumps(data, ensure_ascii=False), a.now()))
        get_db().execute("DELETE FROM spell_casts WHERE campaign_id = ? AND (combat_id != ? OR round < ?)", (cid, cb["id"], cb["round"] - BACK - 1))

    def by_gs(gid):
        for r in get_db().execute("SELECT * FROM spell_casts WHERE status = 'live' ORDER BY id DESC LIMIT 40"):
            if json.loads(r["data"]).get("gs") == gid:
                return r
        return None

    def absorb(cid, gid, before, log_id=None):
        """«Применить» спасбросков: урон и состояния целей — тоже дело того заклинания."""
        r = by_gs(gid)
        if r is None:
            return
        d = json.loads(r["data"])
        d["diff"], d["done"] = merge(d["diff"], changes(cid, before)), True
        d["logs"] = (d.get("logs") or []) + ([log_id] if log_id else [])
        get_db().execute("UPDATE spell_casts SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), r["id"]))

    def side(cid, key):
        """Своя сторона у отряда — герои, НПС-спутники и существа с хозяином."""
        kind, _, ref = key.partition(":")
        if kind == "pc":
            return "party"
        if kind == "npc":
            r = get_db().execute("SELECT companion FROM npcs WHERE id = ?", (ref,)).fetchone()
            return "party" if r and r["companion"] else "foe"
        r = get_db().execute("SELECT extra FROM combatants WHERE id = ?", (ref,)).fetchone()
        return "party" if r and '"owner"' in (r["extra"] or "") else "foe"

    def last(cid, akey):
        """Последнее заклинание другой стороны — этого раунда или прошлого: (строка, данные) или (None, None)."""
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if not cb:
            return None, None
        mine = side(cid, akey)
        for r in db.execute("SELECT * FROM spell_casts WHERE campaign_id = ? AND combat_id = ? AND status = 'live' ORDER BY id DESC", (cid, cb["id"])):
            if cb["round"] - r["round"] > BACK:
                break
            d = json.loads(r["data"])
            e = db.execute("SELECT undone FROM log_entries WHERE id = ?", (d.get("log"),)).fetchone()
            if r["actor"] == akey or side(cid, r["actor"]) == mine or d.get("sid") == "counterspell" or e is None or e["undone"]:
                continue
            return r, dict(d, late=cb["round"] - r["round"])
        return None, None

    def told(cid, d):
        """Что успело сделать заклинание — коротко, для окна «Действие»."""
        gs = get_db().execute("SELECT status FROM group_saves WHERE id = ?", (d["gs"],)).fetchone() if d.get("gs") else None
        if gs and gs["status"] == "open":
            return "спасброски ещё не применены"
        out = []
        for key, x in d["diff"].items():
            s = look_name(cid, key)
            bits = ([f"−{x['hp']} хитов" if x["hp"] > 0 else f"+{-x['hp']} хитов"] if x.get("hp") else []) + \
                [D.CONDITIONS_BY_ID[c]["name"].lower() for c in x.get("conds") or [] if c in D.CONDITIONS_BY_ID]
            if s and bits:
                out.append(f"{s}: {', '.join(bits)}")
        return "; ".join(out[:4])

    def look_name(cid, key):
        last_ = getattr(g, "snap_last", None) if has_request_context() else None
        s = a.subject_by_key(key, cid, a.Snapshot())
        if has_request_context():
            g.snap_last = last_
        return s[4] if s else ""

    def offer(cid, akey):
        """Окну «Действие»: последнее чужое заклинание — {who, name, level, when, did} или None."""
        r, d = last(cid, akey)
        return None if r is None else {"who": d["who"], "name": d["name"], "level": d["level"], "when": "прошлый раунд" if d["late"] else "этот раунд", "did": told(cid, d)}

    def cancel(cid, r, d, snap, notes, gm_notes):
        """Вернуть всё, что сделало заклинание, и закрыть его спасброски и вопросы о реакции."""
        db, back = get_db(), []
        if d.get("gs"):
            gs = db.execute("SELECT * FROM group_saves WHERE id = ? AND status = 'open'", (d["gs"],)).fetchone()
            if gs:
                snap.row("group_saves", gs["id"])
                db.execute("UPDATE group_saves SET status = 'cancelled' WHERE id = ?", (gs["id"],))
                for x in json.loads(gs["data"]).get("rows") or []:
                    for i in x.get("react_asks") or []:
                        db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE id = ? AND status = 'wait'", (i,))
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        for key, x in d["diff"].items():
            s = a.subject_by_key(key, cid, snap)
            if not s:
                continue
            st, ctx, save, gm, pub, t_cb = s
            said, mx, hp = [], a.tracker.max_hp(st, ctx), a.tracker.current_hp(st, ctx)
            if x.get("conds"):
                gone = [c["key"] for c in st["conditions"] if c["key"] in x["conds"]]
                st["conditions"] = [c for c in st["conditions"] if c["key"] not in x["conds"]]
                said += ["снято: " + ", ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in gone)] if gone else []
            if x.get("hp") and hp is not None:
                n = max(0 if x["hp"] > 0 else 1, hp + x["hp"])
                st["hp"] = min(n, mx) if mx else n
                said.append(f"{st['hp'] - hp:+d} хитов".replace("-", "−"))
                if x.get("death") is not None and st["hp"]:
                    st["death"] = dict(x["death"])
                    st["conditions"] = [c for c in st["conditions"] if c["key"] != "unconscious"]
            if x.get("temp"):
                st["temp"] = max(0, int(st.get("temp") or 0) + x["temp"])
            if x.get("marks"):
                left = list(x["marks"])
                st["marks"] = [m for m in st.get("marks") or [] if ident(m) not in left]
            if x.get("ac"):
                st["ac_effects"] = [e for e in st.get("ac_effects") or [] if e.get("key") not in x["ac"]]
            if x.get("exh"):
                st["exhaustion"] = max(0, st["exhaustion"] - x["exh"])
            if x.get("check") and st.get("conc_check") == x["check"]:
                st["conc_check"] = None
            if x.get("conc") and not st.get("conc"):
                st["conc"] = dict(x["conc"])
                said.append(f"снова концентрируется на «{x['conc']['spell']}»")
            if x.get("began") and (st.get("conc") or {}).get("spell") == x["began"]:
                st["conc"], st["conc_check"] = None, None
            save()
            if t_cb and cb is not None:
                a.check_defeat(db, cb, t_cb, st, ctx)
            if said:
                back.append((gm, f"{pub}: {', '.join(said)}"))
            db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE campaign_id = ? AND target = ? AND status = 'wait' AND roll_id IS NULL", (cid, key))
        for lid in [d.get("log")] + (d.get("logs") or []):
            for e in db.execute("SELECT id FROM combat_events WHERE log_id = ?", (lid,)).fetchall():       # отменённый урон — не в итогах боя
                snap.row("combat_events", e["id"])
                db.execute("DELETE FROM combat_events WHERE id = ?", (e["id"],))
        snap.row("spell_casts", r["id"])
        db.execute("UPDATE spell_casts SET status = 'countered' WHERE id = ?", (r["id"],))
        for gm, line in back:
            (gm_notes if gm else notes).append(line)

    def counter(cid, akey, f, slot_level, mod, snap, notes, gm_notes):
        """«Контрзаклинание» записано: удалось ли прервать и что из этого вышло. Возвращает строку для лога."""
        r, d = last(cid, akey)
        lvl = f.get("cs_level", type=int)
        lvl = lvl if lvl is not None and 0 <= lvl <= 9 else (d or {}).get("level")
        name = f"«{d['name']}» ({d['who']})" if d else "заклинание"
        if lvl is not None and lvl > slot_level:
            roll = f.get("cs_d", type=int)
            if roll is None or not 1 <= roll <= 20:
                return f"{name}: ждёт проверку, Сл {10 + lvl}"
            total = roll + mod
            if total < 10 + lvl:
                return f"{name} не прервано: проверка {total} против Сл {10 + lvl}"
            how = f"проверка {total} против Сл {10 + lvl}"
        else:
            how = ""
        if r is None:
            return f"{name} прервано" + (f": {how}" if how else "")
        cancel(cid, r, d, snap, notes, gm_notes)
        return f"{name} прервано" + (f": {how}" if how else "") + ", его урон и эффекты сняты"

    a.cast_look, a.cast_remember, a.cast_absorb, a.cast_offer, a.cast_counter = look, remember, absorb, offer, counter
