"""Погоня без поля: «Начать погоню» рядом с «Начать бой» на «Отряде».

Мастер отмечает беглецов и преследователей и стартовое расстояние — у всех и на телевизоре дорожка: фишки бегут слева
направо, между ними — расстояние в футах. «Ход» и «Рывок»: бесплатных рывков 3 + модификатор Телосложения («Бесплатных
рывков: 2 из 4»), дальше — подсказка «проверка Телосложения Сл 10, провал — истощение». Осложнение по таблице (город,
дикая местность или своя таблица Мастера, turntables/chase_tables.py): бросает тот, кто сходил, достаётся следующему по очереди
(turntables/chase_rules.py); если в нём спасбросок героя — «Открыть спасбросок». Беглец вне
видимости — «Попробовать скрыться»: его Скрытность против пассивного Восприятия преследователей, видно, кто его потерял.
«Закончить» — итог «ушли / пойманы» и запись в лог. На поле — та же дорожка по клеткам (turntables/vtt_chase.py).

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json

from flask import abort, flash, redirect, request, url_for

from turntables import chase_rules as CR
from turntables import chase_tables as CT
from turntables import rule_nums as RN
from turntables import speeds as S
from turntables import vtt_chase as VC

SCHEMA = """
CREATE TABLE IF NOT EXISTS chases (              -- погоня без поля
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}'
);
"""
AB_RX, AB, check_options = CR.AB_RX, CR.AB, CR.check_options     # общий разбор осложнений (turntables/chase_rules.py)
free_dashes = CR.free_dashes


def lost_by(stealth, pursuers):
    """Кто потерял беглеца: [(имя, пассивное Восприятие, потерял ли)]; ушёл — если потеряли все."""
    rows = [(p["name"], p.get("pp", 10), stealth > p.get("pp", 10)) for p in pursuers if not p.get("out")]
    return rows, bool(rows) and all(x[2] for x in rows)


def install(a):
    app, get_db = a.app, a.get_db

    def load(cid):
        r = get_db().execute("SELECT data FROM chases WHERE campaign_id = ?", (cid,)).fetchone()
        d = json.loads(r["data"]) if r else None
        return d if d and d.get("on") else None

    def save(cid, d):
        if d is None:
            get_db().execute("DELETE FROM chases WHERE campaign_id = ?", (cid,))
        else:
            get_db().execute("INSERT INTO chases (campaign_id, data) VALUES (?, ?) ON CONFLICT(campaign_id) DO UPDATE SET data = excluded.data",
                             (cid, json.dumps(d, ensure_ascii=False)))
        a.bump(cid)

    def view(cid):
        d = load(cid)
        if d is None:
            return None
        admin = a.is_admin()
        uid = a.current_user()["id"] if a.current_user() else None
        rs = []
        for r in VC.gaps(d["runners"]) + [x for x in d["runners"] if x.get("out")]:
            item = {k: r.get(k) for k in ("id", "name", "side", "pos", "gap", "out", "result")}
            if (r.get("mode") or "walk") != "walk":            # летит, плывёт — видно всем
                item.update(by=S.SELF[r["mode"]], by_icon=S.ICONS[r["mode"]])
            if admin or r.get("owner") == uid:
                item.update(speed=CR.pace(r), free=r["free"], dashes=r["dashes"], exh=r.get("exh", 0), mine=r.get("owner") == uid,
                            con_wait=r.get("con_wait"), con_due=r.get("con_due"))
            if admin:
                item.update(pp=r.get("pp"), key=r.get("key"), modes=CR.modes(r))
            rs.append(item)
        lo = min([r["pos"] for r in d["runners"]] + [0])
        hi = max([r["pos"] for r in d["runners"]] + [lo + 1])
        for r in rs:
            r["x"] = round(4 + 92 * (r["pos"] - lo) / max(1, hi - lo), 1)
        last = d.get("last")
        if last and not admin:            # кнопка действия строки и номер спасброска — только Мастеру
            last = {k: last.get(k) for k in ("who", "by", "roll", "text", "die")}
        return {"round": d.get("round", 1), "terrain": d.get("terrain", "city"), "terrain_name": CT.name(d), "die": CT.die(d),
                "own": CT.options(get_db(), d) if admin else [],
                "runners": rs, "last": last, "notes": VC.notes(CR.nums(d), d.get("table")) if admin else {}, "dash_dc": CR.nums(d)["dash_dc"],
                "ask": dict(d["ask"], next=CR.next_id(d, d["ask"]["id"])) if admin and d.get("ask") else None}

    app.jinja_env.globals["party_chase"] = view
    app.jinja_env.globals["chase_own"] = lambda: CT.own(get_db()) if a.is_admin() else []
    a.party_chase_view = view

    def add_exhaustion(d, r, notes):
        """Провал проверки Телосложения после лишнего рывка: уровень истощения бегущему (и герою в его листе)."""
        CR.tire(a, r, out=CR.nums(d)["chase_out"])
        notes.append(f"🏃 {r['name']}: истощение {r['exh']}" + (", выбывает из погони" if r.get("out") else ""))

    def roll_answered(cid, meta, total, dc, chid):
        """Ответ на окно «Проверка: Телосложение» после лишнего рывка (app.roll_answer → ROLL_HOOKS)."""
        if not meta.get("chase_exh"):
            return
        d = load(cid)
        r = next((x for x in (d or {}).get("runners", []) if x["id"] == meta["chase_exh"]), None)
        if r is None:
            return
        r.pop("con_wait", None)
        notes = []
        if total < (dc or CR.nums(d)["dash_dc"]):
            notes.append(f"🏃 {r['name']}: проверка Телосложения {total} — провал")
            add_exhaustion(d, r, notes)
        else:
            notes.append(f"🏃 {r['name']}: проверка Телосложения {total} — выдержана, истощения нет")
        save(cid, d)
        a.log_event(cid, notes, kind="combat")

    a.ROLL_HOOKS.append(roll_answered)

    def start_pos(raw, side, gap):
        """Стартовое расстояние участника (1.3): своё число или по умолчанию — беглец на форе, преследователь в начале."""
        try:
            return max(0, min(2000, int(str(raw).strip())))
        except (TypeError, ValueError):
            return gap if side == "quarry" else 0

    def pp_of(key, cid):
        c = a.combat_creature(key, cid) if key else None
        if c and c.get("calc"):
            return int(c["calc"].get("passive") or 10)
        return None

    @app.route("/campaign/<int:cid>/chase", methods=["POST"])
    @a.admin_required
    def party_chase(cid):
        """Погоня без поля: start, move, dash, exh, out, comp, trouble, hide, round, terrain, end."""
        a.get_campaign(cid)
        f = request.form
        act, d = "mode" if f.get("mode") else f.get("action"), load(cid)
        snap = a.Snapshot()
        back = redirect(url_for("party", cid=cid) + "#combat")
        if act == "start":
            chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,))}
            gap = max(5, min(2000, f.get("gap", type=int) or 60))
            runners, n, nums = [], 0, a.campaign_rules(cid)["nums"]
            for v in f.getlist("pc"):
                if not v.isdigit() or int(v) not in chars:
                    continue
                ch = chars[int(v)]
                side = "quarry" if f.get(f"side_pc_{v}") == "quarry" else "pursuer"
                con = next((a.dnd_data.mod(x["score"]) for x in ch["calc"]["abilities"] if x["id"] == "con"), 0)
                n += 1
                runners.append({"id": n, "key": f"pc:{ch['id']}", "owner": ch["owner_id"], "name": ch["name"], "side": side,
                                "pos": start_pos(f.get(f"pos_pc_{v}"), side, gap), **CR.gait(S.as_dict(ch["calc"].get("speeds")) or {"walk": ch["calc"].get("speed")}), "free": free_dashes(con, nums),
                                "dashes": 0, "exh": CR.tired_already(a, f"pc:{ch['id']}"), "out": False, "pp": int(ch["calc"].get("passive") or 10), "con": con})
            for i, name in enumerate(f.getlist("foe_name")):
                name = " ".join(name.split())[:60]
                if not name:
                    continue
                mon = a.bestiary.get((f.getlist("foe_ref") + [""] * 99)[i], get_db()) or next(
                    (a.bestiary.get(p["ref"], get_db()) for p in a.bestiary.picker(get_db()) if p["name"].replace("★", "").strip().lower() == name.lower()), None)
                side = "quarry" if (f.getlist("foe_side") + ["pursuer"] * 99)[i] == "quarry" else "pursuer"
                count = max(1, min(10, int((f.getlist("foe_count") + ["1"] * 99)[i] or 1)))
                for k in range(count):
                    n += 1
                    con = (int((mon or {}).get("ab", [10] * 6)[2]) - 10) // 2
                    walk, more = S.statblock((mon or {}).get("speed"))
                    ways = {"walk": walk, **{g["k"]: g["ft"] for g in more}}
                    from turntables.monsters_plus import passive_perception
                    runners.append({"id": n, "key": "", "owner": None, "name": name + (f" {k + 1}" if count > 1 else ""), "side": side,
                                    "pos": start_pos((f.getlist("foe_pos") + [""] * 99)[i], side, gap), **CR.gait(ways), "free": free_dashes(con, nums),
                                    "dashes": 0, "exh": 0, "out": False, "pp": passive_perception(mon) if mon else 10, "con": con})
            if not any(r["side"] == "quarry" for r in runners) or not any(r["side"] == "pursuer" for r in runners):
                flash("Для погони нужны хотя бы один беглец и один преследователь.", "error")
                return back
            where = CT.take(get_db(), f.get("terrain"))
            if where is None:
                flash("Этой таблицы для погони больше нет. Выберите местность заново.", "error")
                return back
            d = dict({"on": True, "round": 1, "runners": runners, "last": None, "nums": RN.snap(nums)}, **where)
            save(cid, d)
            usual = all(r["pos"] == (gap if r["side"] == "quarry" else 0) for r in runners)
            a.log_event(cid, "🏃 Погоня: " + ", ".join(r["name"] for r in runners if r["side"] == "quarry") + " убегает от "
                        + ", ".join(r["name"] for r in runners if r["side"] == "pursuer")
                        + (f" (фора {gap} фт.)" if usual else " (старт: " + ", ".join(f"{r['name']} {r['pos']} фт." for r in runners) + ")"),
                        kind="combat", undo=snap.dump())
            get_db().commit()
            return back
        if d is None:
            flash("Погоня не идёт.", "error")
            return back
        if act == "end":
            esc = [r["name"] for r in d["runners"] if r["side"] == "quarry" and r.get("result") == "escaped"]
            rest = [r["name"] for r in d["runners"] if r["side"] == "quarry" and r.get("result") != "escaped"]
            parts = (["ушли: " + ", ".join(esc)] if esc else []) + ([("пойманы: " if f.get("caught") == "1" else "остались: ") + ", ".join(rest)] if rest else [])
            line = "🏃 Погоня закончена" + (": " + "; ".join(parts) if parts else "")
            save(cid, None)
            a.log_event(cid, line, kind="combat")
            get_db().commit()
            return back
        if act == "round":
            d["round"] = int(d.get("round", 1)) + 1
            d["ask"] = None
        elif act == "terrain":
            where = CT.take(get_db(), f.get("terrain"))
            if where is None:
                flash("Этой таблицы для погони больше нет.", "error")
                return back
            d.update(where)
        else:
            r, nums = next((x for x in d["runners"] if x["id"] == f.get("id", type=int)), None), CR.nums(d)
            if r is None:
                abort(404)
            dash_dc = nums["dash_dc"]
            if act in ("move", "dash"):
                step = CR.pace(r) * (2 if act == "dash" else 1)          # истощение 2 и выше — шаг вдвое короче
                r["pos"] += step
                if act == "dash":
                    r["dashes"] += 1
                    if r["dashes"] > r["free"]:          # сверх бесплатных — проверка Телосложения, провал — истощение (1.3)
                        ch = a.get_character(int(r["key"][3:])) if r.get("key", "").startswith("pc:") else None
                        asked = CR.ask_roll(a, cid, ch, "ability", "con", dash_dc, f"Погоня: рывок сверх бесплатных ({r['dashes']} из {r['free']}). Провал — уровень истощения.",
                                         {"chase_exh": r["id"]}) if ch else None
                        if asked:
                            r["con_wait"] = True
                            flash(f"{r['name']}: рывок сверх бесплатных — у игрока окно проверки Телосложения Сл {dash_dc}.", "ok")
                        else:
                            r["con_due"] = True
                            flash(f"{r['name']}: рывок сверх бесплатных — впишите к20 проверки Телосложения в строке.", "ok")
                CR.turn_done(d, r)             # конец хода бегущего — «Осложнение: попросить к20»
            elif act == "mode":
                if not CR.take_mode(r, f.get("mode")):
                    flash(f"{r['name']}: такой скорости нет.", "error")
                    return back
            elif act == "exh":
                notes = []
                add_exhaustion(d, r, notes)
                a.log_event(cid, notes, kind="combat")
            elif act == "con":             # проверка Телосложения существа после лишнего рывка: к20 + Тел против Сл
                roll = f.get("con_roll", type=int)
                if roll is None or not 1 <= roll <= 20:
                    flash("Проверка Телосложения: впишите число от 1 до 20.", "error")
                    return back
                r.pop("con_due", None)
                total, notes = roll + int(r.get("con") or 0), []
                notes.append(f"🏃 {r['name']}: проверка Телосложения {total} — " + ("провал" if total < dash_dc else "выдержана"))
                if total < dash_dc:
                    add_exhaustion(d, r, notes)
                a.log_event(cid, notes, kind="combat")
            elif act == "noask":
                d["ask"] = None
            elif act == "out":
                r["out"] = not r.get("out")
            elif act in ("comp", "trouble"):      # comp — к20 сходившего, осложнение следующему (или to); trouble — самому участнику
                roll, die = f.get("roll", type=int), CT.die(d)
                if roll is None or not 1 <= roll <= die:
                    flash(f"Осложнение: впишите число от 1 до {die}.", "error")
                    return back
                clear = CT.row(d, roll) is None
                # спасбросок или проверка героя — сразу окном у игрока (из вариантов — лучший)
                hit = CT.strike(a, cid, d, r, roll, r["id"] if act == "trouble" else f.get("to", type=int), f.get("open") != "0")
                a.log_event(cid, f"🏃 {r['name']}: к{die} {roll}, без осложнений" if clear else
                            f"🏃 Осложнение, {hit['name']}: {d['last']['text']} (к{die}: {roll}" + (f", бросок: {r['name']})" if hit is not r else ")"), kind="combat")
            elif act == "hide":
                stealth = f.get("stealth", type=int)
                if stealth is None:
                    flash("Впишите итог Скрытности беглеца.", "error")
                    return back
                rows, gone = lost_by(stealth, [p for p in d["runners"] if p["side"] == "pursuer"])
                lost = [n_ for n_, pp, l_ in rows if l_]
                if gone:
                    r.update(out=True, result="escaped")
                a.log_event(cid, f"🏃 {r['name']} пытается скрыться (Скрытность {stealth}): " +
                            ("ушёл, его потеряли все" if gone else ("потеряли: " + ", ".join(lost) if lost else "все видят его")), kind="combat")
            else:
                abort(400)
        save(cid, d)
        get_db().commit()
        return back
