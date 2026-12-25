"""«Контрзаклинание» отменяет чужое заклинание: возвращает хиты, снимает состояния, метки и КД, которые оно успело наложить.

По книге прерывают заклинание, пока его накладывают. На сайте всё записывают чуть позже, поэтому отменить можно последнее
заклинание другой стороны — этого раунда или прошлого, если новый уже начался. Более старые не отменяются.

Как это устроено: действие «Заклинание» в бою запоминает, чем цели отличались до и после него (таблица spell_casts).
Спасброски по области бросают позже — их «Применить» дописывает свои изменения сюда же. Отмена применяет разницу назад к
нынешнему состоянию: чужой урон, полученный после, остаётся. Ячейка и действие заклинателя потрачены, как по правилам.

Прервать можно и чужое «Контрзаклинание»: тогда заклинание, которое оно прервало, срабатывает. Для этого отмена запоминает,
что именно она вернула (back в данных заклинания), а «Контрзаклинание» — какое заклинание оно прервало (cut). Цепочка может
быть любой длины: каждое новое «Контрзаклинание» переворачивает всё, что стоит за прерванным (flip).

Подключение: install(app_module) из turntables/combat_plus.py, после group_saves и reactions.
"""
import json

from flask import g, has_request_context

from turntables import conc_holds
from turntables import dnd_data as D

SCHEMA = """
CREATE TABLE IF NOT EXISTS spell_casts (         -- заклинания этого боя: что они изменили — для «Контрзаклинания»
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    combat_id   INTEGER NOT NULL,
    round       INTEGER NOT NULL,
    actor       TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',      -- {who, name, sid, level, log, gs, diff: {участник: что изменилось}, cut, back}
    status      TEXT NOT NULL DEFAULT 'live',    -- live | countered
    created_at  TEXT NOT NULL
);
"""
BACK = 1                  # на сколько раундов назад ещё можно отменить


def ident(m):
    """Метка без того, что тикает само: по ней узнаём ту же метку после хода."""
    return json.dumps({k: v for k, v in m.items() if k not in ("rounds", "until", "id", "of", "n")}, sort_keys=True, ensure_ascii=False)


def diff_of(b, a):
    """Чем участник отличается после заклинания: {hp, temp — сколько потерял (меньше нуля — получил), up — поднят с 0 хитов,
    conds — новые состояния, lost — снятые, marks, ac, exh, conc, began, check, death и death_to — отметки спасбросков от смерти до и после}."""
    out = {}
    if b["hp"] is not None and a["hp"] is not None and b["hp"] != a["hp"]:
        out["hp"] = b["hp"] - a["hp"]
        out["up"] = b["hp"] == 0                     # лежал с 0 хитов — лечение его подняло
    if b["temp"] != a["temp"]:
        out["temp"] = b["temp"] - a["temp"]
    was = {c["key"] for c in b["conditions"]}
    out["conds"] = [c["key"] for c in a["conditions"] if c["key"] not in was]
    now = {c["key"] for c in a["conditions"]}
    out["lost"] = [dict(c) for c in b["conditions"] if c["key"] not in now]         # лечение снимает «Без сознания»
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
        out["death"], out["death_to"] = b["death"], a["death"]
    return {k: v for k, v in out.items() if v}


def keep(st, hp):
    """Всё, что отмена заклинания может поменять у участника (hp — его нынешние хиты)."""
    return {"hp": hp, "temp": int(st.get("temp") or 0), "conds": [dict(c) for c in st["conditions"]], "marks": [dict(m) for m in st.get("marks") or []],
            "ac": [dict(e) for e in st.get("ac_effects") or []], "exh": st.get("exhaustion") or 0, "conc": dict(st["conc"]) if st.get("conc") else None,
            "check": st.get("conc_check"), "death": dict(st.get("death") or {})}


def gap(was, aft):
    """Что отмена поменяла: числа и одиночные поля — парой [было, стало]; состояния, метки и эффекты КД — те, что она сняла;
    conds_new — состояния, которые она вернула. По этому заклинание возвращается, если прервано само «Контрзаклинание»."""
    out = {k: [was[k], aft[k]] for k in ("hp", "temp", "exh", "conc", "check", "death") if was[k] != aft[k]}
    left = {c["key"] for c in aft["conds"]}
    out["conds"] = [c for c in was["conds"] if c["key"] not in left]
    out["conds_new"] = [c["key"] for c in aft["conds"] if c["key"] not in {x["key"] for x in was["conds"]}]
    left = [ident(m) for m in aft["marks"]]
    out["marks"] = [m for m in was["marks"] if ident(m) not in left]
    left = {e.get("key") for e in aft["ac"]}
    out["ac"] = [e for e in was["ac"] if e.get("key") not in left]
    return {k: v for k, v in out.items() if v}


def merge(old, new):
    """Изменения заклинания и потом спасбросков по нему — вместе."""
    for key, d in new.items():
        o = old.setdefault(key, {})
        for k, v in d.items():
            o[k] = o.get(k, 0) + v if k in ("hp", "temp", "exh") else o.get(k, []) + [x for x in v if x not in o.get(k, [])] if k in ("conds", "lost", "marks", "ac") else o.get(k) or v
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
        if a.veiled(cid, actor):          # колдовал спрятанный на поле: героям его не видно — прервать такое заклинание может только Мастер
            data["unseen"] = True
        cut = g.pop("cast_cut", None) if has_request_context() else None
        if sid == "counterspell" and cut:        # что оно прервало: если прервут его само, это заклинание вернётся
            data["cut"] = cut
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
        """Последнее заклинание другой стороны — этого раунда или прошлого: (строка, данные) или (None, None).
        Им бывает и чужое «Контрзаклинание»: прервать его — значит вернуть заклинание, которое оно прервало."""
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
            if r["actor"] == akey or side(cid, r["actor"]) == mine or e is None or e["undone"] or d.get("unseen") and not a.is_admin():
                continue
            return r, dict(d, late=cb["round"] - r["round"])
        return None, None

    def cut_of(d):
        """Заклинание, которое прервало это «Контрзаклинание»: (строка, данные) или (None, None)."""
        v = get_db().execute("SELECT * FROM spell_casts WHERE id = ?", (d.get("cut") or 0,)).fetchone()
        return (v, json.loads(v["data"])) if v else (None, None)

    def fate(d):
        """Чем кончится, если прервать это «Контрзаклинание»: словами, или "" — оно ничего не прервало.
        В начале цепочки «Контрзаклинаний» стоит обычное заклинание: оно либо сработает, либо снова будет прервано."""
        v, vd = cut_of(d)
        if v is None or v["status"] != "countered":
            return ""
        base, bd = v, vd
        while bd.get("sid") == "counterspell":
            base, bd = cut_of(bd)
            if base is None:
                return "ничего не изменится"            # в начале цепочки «Контрзаклинание», которое само ничего не прервало
        return f"«{bd['name']}» ({bd['who']}) " + ("сработает" if base["status"] == "countered" else "снова прервано")

    def told(cid, d):
        """Что успело сделать заклинание — коротко, для окна «Действие»."""
        if d.get("sid") == "counterspell":
            vd = cut_of(d)[1]
            return f"прервало «{vd['name']}» ({vd['who']})" if fate(d) else "ничего не прервало"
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
        """Окну «Действие»: последнее чужое заклинание — {who, name, level, when, did, then} или None.
        then — что выйдет, если прервать чужое «Контрзаклинание»; у остальных заклинаний пусто."""
        r, d = last(cid, akey)
        return None if r is None else {"who": d["who"], "name": d["name"], "level": d["level"], "when": "прошлый раунд" if d["late"] else "этот раунд", "did": told(cid, d),
                                       "then": (fate(d) or "менять нечего") if d.get("sid") == "counterspell" else ""}

    def cancel(cid, r, d, snap, notes, gm_notes):
        """Вернуть всё, что сделало заклинание, и закрыть его спасброски и вопросы о реакции."""
        db, back, undo = get_db(), [], {"st": {}, "asks": [], "events": []}
        if d.get("gs"):
            gs = db.execute("SELECT * FROM group_saves WHERE id = ? AND status = 'open'", (d["gs"],)).fetchone()
            if gs:
                snap.row("group_saves", gs["id"])
                db.execute("UPDATE group_saves SET status = 'cancelled' WHERE id = ?", (gs["id"],))
                undo["gs"] = gs["id"]
                for x in json.loads(gs["data"]).get("rows") or []:
                    for i in x.get("react_asks") or []:
                        if db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE id = ? AND status = 'wait'", (i,)).rowcount:
                            undo["asks"].append(i)
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        for key, x in d["diff"].items():
            s = a.subject_by_key(key, cid, snap)
            if not s:
                continue
            st, ctx, save, gm, pub, t_cb = s
            said, mx, hp = [], a.tracker.max_hp(st, ctx), a.tracker.current_hp(st, ctx)
            was = keep(st, hp)
            if x.get("conds"):
                gone = [c["key"] for c in st["conditions"] if c["key"] in x["conds"]]
                st["conditions"] = [c for c in st["conditions"] if c["key"] not in x["conds"]]
                said += ["снято: " + ", ".join(D.CONDITIONS_BY_ID[c]["name"].lower() for c in gone)] if gone else []
            if x.get("hp") and hp is not None:
                # урон возвращается весь; лечение снимается не ниже 1 хита — кроме того, кого оно подняло с нуля: тот снова лежит
                n = max(0 if x["hp"] > 0 or x.get("up") else 1, hp + x["hp"])
                st["hp"] = min(n, mx) if mx else n
                said.append(f"{st['hp'] - hp:+d} хитов".replace("-", "−"))
            down = a.tracker.current_hp(st, ctx) == 0
            again = [dict(c) for c in x.get("lost") or [] if (down or c["key"] != "unconscious") and not any(h["key"] == c["key"] for h in st["conditions"])]
            if again:               # состояния, которые заклинание сняло: лежащий снова без сознания
                st["conditions"] += again
                said.append("снова: " + ", ".join(D.CONDITIONS_BY_ID[c["key"]]["name"].lower() for c in again if c["key"] in D.CONDITIONS_BY_ID))
            if x.get("death") is not None and not down:          # на ногах: отметки — какие были до заклинания; у поднятого с нуля их нет
                st["death"] = {"s": 0, "f": 0} if x.get("up") else dict(x["death"])
                st["conditions"] = [c for c in st["conditions"] if c["key"] != "unconscious"]
            elif x.get("death") is not None:
                # лежит с 0 хитов: отметки спасбросков от смерти — как без заклинания. Свои броски, сделанные после него, остаются
                to, old = x.get("death_to") or st["death"], dict(st["death"])
                st["death"] = {k: max(0, min(3, st["death"][k] + x["death"][k] - to[k])) for k in ("s", "f")}
                if st["death"] != old:
                    said.append(f"спасброски от смерти: успехов {st['death']['s']}, провалов {st['death']['f']}")
            if key.startswith("pc:") and ctx.dead and (x.get("death_to") or {}).get("f", 0) >= 3 and st["death"]["f"] < 3:
                risen = db.execute("SELECT id, name, owner_id FROM characters WHERE id = ? AND status = 'dead'", (key[3:],)).fetchone()
                if risen:           # заклинание убило — прерванное, оно не убивало: статус «Погиб» снимается («Отменить» вернёт)
                    db.execute("UPDATE characters SET status = 'alive' WHERE id = ?", (risen["id"],))
                    said.append("гибель отменена")
                    if has_request_context():
                        a.notify_owner(risen, f"{risen['name']}: статус «{a.CHARACTER_STATUSES['alive']}»", a.url_for("character_view", cid=risen["id"]))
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
            changed = gap(was, keep(st, a.tracker.current_hp(st, ctx)))
            if changed:
                undo["st"][key] = changed
            save()
            if t_cb and cb is not None:
                a.check_defeat(db, cb, t_cb, st, ctx)
            if said:
                back.append((gm, f"{pub}: {', '.join(said)}"))
            db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE campaign_id = ? AND target = ? AND status = 'wait' AND roll_id IS NULL", (cid, key))
        for lid in [d.get("log")] + (d.get("logs") or []):
            for e in db.execute("SELECT * FROM combat_events WHERE log_id = ?", (lid,)).fetchall():       # отменённый урон — не в итогах боя
                snap.row("combat_events", e["id"])
                undo["events"].append(dict(e))
                db.execute("DELETE FROM combat_events WHERE id = ?", (e["id"],))
        snap.row("spell_casts", r["id"])
        db.execute("UPDATE spell_casts SET status = 'countered', data = ? WHERE id = ?",
                   (json.dumps(dict({k: v for k, v in d.items() if k != "late"}, back=undo), ensure_ascii=False), r["id"]))
        for gm, line in back:
            (gm_notes if gm else notes).append(line)

    def restore(cid, r, d, snap, notes, gm_notes):
        """Прерванное заклинание всё-таки срабатывает (прервано «Контрзаклинание», которое его прервало): всё, что сняла
        отмена, возвращается. Где с тех пор ничего не менялось, участник становится таким, каким был до отмены; где менялось,
        хиты сдвигаются на ту же величину, а состояния и метки добавляются к нынешним."""
        db, back, undo = get_db(), [], d.get("back") or {}
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        for key, x in (undo.get("st") or {}).items():
            s = a.subject_by_key(key, cid, snap)
            if not s:
                continue
            st, ctx, save, gm, pub, t_cb = s
            said, mx, hp = [], a.tracker.max_hp(st, ctx), a.tracker.current_hp(st, ctx)
            if "hp" in x and hp is not None:
                n = x["hp"][0] if hp == x["hp"][1] else max(0, hp + x["hp"][0] - x["hp"][1])
                st["hp"] = min(n, mx) if mx else n
                said += [f"{st['hp'] - hp:+d} хитов".replace("-", "−")] if st["hp"] != hp else []
            if "temp" in x:
                now = int(st.get("temp") or 0)
                st["temp"] = x["temp"][0] if now == x["temp"][1] else max(0, now + x["temp"][0] - x["temp"][1])
            if x.get("conds_new"):
                st["conditions"] = [c for c in st["conditions"] if c["key"] not in x["conds_new"]]
            have = {c["key"] for c in st["conditions"]}
            again = [dict(c) for c in x.get("conds") or [] if c["key"] not in have]
            st["conditions"] += again
            said += ["снова: " + ", ".join(D.CONDITIONS_BY_ID[c["key"]]["name"].lower() for c in again if c["key"] in D.CONDITIONS_BY_ID)] if again else []
            have = [ident(m) for m in st.get("marks") or []]
            st["marks"] = list(st.get("marks") or []) + [dict(m) for m in x.get("marks") or [] if ident(m) not in have]
            have = {e.get("key") for e in st.get("ac_effects") or []}
            st["ac_effects"] = list(st.get("ac_effects") or []) + [dict(e) for e in x.get("ac") or [] if e.get("key") not in have]
            if "exh" in x:
                st["exhaustion"] = max(0, min(6, st["exhaustion"] + x["exh"][0] - x["exh"][1]))
            if "death" in x and st.get("death") == x["death"][1]:
                st["death"] = dict(x["death"][0])
            if "check" in x and st.get("conc_check") == x["check"][1]:
                st["conc_check"] = x["check"][0]
            if "conc" in x and (st.get("conc") or None) == x["conc"][1]:
                st["conc"] = dict(x["conc"][0]) if x["conc"][0] else None
                said.append(f"снова концентрируется на «{st['conc']['spell']}»" if st["conc"] else f"концентрация на «{x['conc'][1]['spell']}» прервана")
            save()
            if t_cb and cb is not None:
                a.check_defeat(db, cb, t_cb, st, ctx)
            if said:
                back.append((gm, f"{pub}: {', '.join(said)}"))
        gs = db.execute("SELECT id FROM group_saves WHERE id = ? AND status = 'cancelled'", (undo.get("gs") or 0,)).fetchone()
        if gs:              # спасброски по области снова ждут броска — вместе с вопросами о реакции
            snap.row("group_saves", gs["id"])
            db.execute("UPDATE group_saves SET status = 'open' WHERE id = ?", (gs["id"],))
            for i in undo.get("asks") or []:
                db.execute("UPDATE reaction_asks SET status = 'wait' WHERE id = ? AND status = 'skipped'", (i,))
        for e in undo.get("events") or []:         # его урон снова в итогах боя
            if not db.execute("SELECT 1 FROM combat_events WHERE id = ?", (e["id"],)).fetchone():
                snap.row("combat_events", e["id"])
                db.execute(f"INSERT INTO combat_events ({', '.join(e)}) VALUES ({', '.join('?' * len(e))})", tuple(e.values()))
        snap.row("spell_casts", r["id"])
        db.execute("UPDATE spell_casts SET status = 'live', data = ? WHERE id = ?",
                   (json.dumps({k: v for k, v in d.items() if k not in ("late", "back")}, ensure_ascii=False), r["id"]))
        for gm, line in back:
            (gm_notes if gm else notes).append(line)

    def flip(cid, r, d, snap, notes, gm_notes, said=None):
        """Заклинание меняет «действует» на «прервано» или наоборот — со всем, что из этого следует. У «Контрзаклинания»
        следствие одно: заклинание, которое оно прервало, меняется так же, и так по всей цепочке. Возвращает, что вышло, словами."""
        top, said, who = said is None, [] if said is None else said, f"«{d['name']}» ({d['who']})"
        if d.get("sid") == "counterspell":
            live = r["status"] == "live"
            snap.row("spell_casts", r["id"])
            get_db().execute("UPDATE spell_casts SET status = ? WHERE id = ?", ("countered" if live else "live", r["id"]))
            if not top:
                said.append(f"{who} " + ("снова прервано" if live else "снова действует"))
            v, vd = cut_of(d)
            if v is not None:
                flip(cid, v, vd, snap, notes, gm_notes, said)
        elif r["status"] == "live":
            with conc_holds.hands_off():          # состояния, которые держала концентрация, снимает и запоминает сама отмена
                cancel(cid, r, d, snap, notes, gm_notes)
            said.append(f"{who} прервано, его урон и эффекты сняты")
        elif r["status"] == "countered":
            with conc_holds.hands_off():
                restore(cid, r, d, snap, notes, gm_notes)
            said.append(f"{who} срабатывает")
        return said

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
        if has_request_context():
            g.cast_cut = r["id"]                 # remember запишет, какое заклинание прервано
        if d.get("sid") == "counterspell":       # прервано чужое «Контрзаклинание»: то, что оно прервало, срабатывает
            said = flip(cid, r, d, snap, notes, gm_notes)
            return f"{name} прервано" + (f": {how}" if how else "") + ("; " + "; ".join(said) if said else "")
        with conc_holds.hands_off():
            cancel(cid, r, d, snap, notes, gm_notes)
        return f"{name} прервано" + (f": {how}" if how else "") + ", его урон и эффекты сняты"

    a.cast_look, a.cast_remember, a.cast_absorb, a.cast_offer, a.cast_counter = look, remember, absorb, offer, counter
