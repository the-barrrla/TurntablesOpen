"""Погоня без поля: «Начать погоню» рядом с «Начать бой» на «Отряде».

Мастер отмечает беглецов и преследователей и стартовое расстояние — у всех и на телевизоре дорожка: фишки бегут слева
направо, между ними — расстояние в футах. «Ход» и «Рывок»: бесплатных рывков 3 + модификатор Телосложения («Бесплатных
рывков: 2 из 4»), дальше — подсказка «проверка Телосложения Сл 10, провал — истощение». Осложнение по к20 (город или
дикая местность, таблицы — как в погоне на поле); если в нём спасбросок героя — «Открыть спасбросок». Беглец вне
видимости — «Попробовать скрыться»: его Скрытность против пассивного Восприятия преследователей, видно, кто его потерял.
«Закончить» — итог «ушли / пойманы» и запись в лог. На поле — та же дорожка по клеткам (turntables/vtt_chase.py).

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, flash, redirect, request, url_for

from turntables import vtt_chase as VC

SCHEMA = """
CREATE TABLE IF NOT EXISTS chases (              -- погоня без поля
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}'
);
"""
AB_RX = re.compile(r"(спасбросок|проверк\w*)\s+(Силы|Ловкости|Телосложения|Интеллекта|Мудрости|Харизмы)[^С]*?Сл\s*(\d+)")
AB = {"Силы": "str", "Ловкости": "dex", "Телосложения": "con", "Интеллекта": "int", "Мудрости": "wis", "Харизмы": "cha"}
# проверка в осложнении: «Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 15» — варианты и Сл
CHECK_RX = re.compile(r":\s*([^:;]*?)\s+Сл\s*(\d+)")
OPTION_RX = re.compile(r"(Сила|Ловкость|Телосложение|Интеллект|Мудрость|Харизма)(?:\s*\(([^)]+)\))?")
AB_NOM = {"Сила": "str", "Ловкость": "dex", "Телосложение": "con", "Интеллект": "int", "Мудрость": "wis", "Харизма": "cha"}
DASH_DC = 10


def check_options(text):
    """Проверка (не спасбросок) в строке осложнения: ([(характеристика, навык или None)], Сл) или None."""
    m = CHECK_RX.search(text or "")
    if not m or "спасбросок" in m.group(1).lower():
        return None
    opts = [(AB_NOM[a], s.strip() if s else None) for a, s in OPTION_RX.findall(m.group(1))]
    return (opts, int(m.group(2))) if opts else None


def free_dashes(con_mod):
    return max(0, 3 + con_mod)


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
            if admin or r.get("owner") == uid:
                item.update(speed=r["speed"], free=r["free"], dashes=r["dashes"], exh=r.get("exh", 0), mine=r.get("owner") == uid,
                            con_wait=r.get("con_wait"), con_due=r.get("con_due"))
            if admin:
                item.update(pp=r.get("pp"), key=r.get("key"))
            rs.append(item)
        lo = min([r["pos"] for r in d["runners"]] + [0])
        hi = max([r["pos"] for r in d["runners"]] + [lo + 1])
        for r in rs:
            r["x"] = round(4 + 92 * (r["pos"] - lo) / max(1, hi - lo), 1)
        return {"round": d.get("round", 1), "terrain": d.get("terrain", "city"), "terrain_name": VC.TERRAINS.get(d.get("terrain"), "Город"),
                "runners": rs, "last": d.get("last"), "notes": {"dash": VC.DASH_NOTE, "escape": VC.ESCAPE_NOTE} if admin else {},
                "ask": d.get("ask") if admin else None}

    app.jinja_env.globals["party_chase"] = view
    a.party_chase_view = view

    def ask_roll(cid, ch, kind, ref, dc, note, meta):
        """Окно «Мастер просит бросок» у игрока героя (проверка навыка или характеристики) — Сл ему не видна."""
        spec = a.roll_spec(ch["calc"], kind, ref)
        if not spec or not ch.get("owner_id"):
            return None
        db = get_db()
        rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, '', ?, ?, ?, 0, ?)",
                         (cid, spec[0], dc, note[:200], a.now(), json.dumps(meta, ensure_ascii=False))).lastrowid
        db.execute("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", (rid, ch["id"], spec[1]))
        a.bump(cid)
        return spec[0]

    def best_check(ch, opts):
        """Из вариантов «Сила (Атлетика) или Ловкость (Акробатика)» — тот, где у героя больше бонус: (вид, ссылка)."""
        skills = {s["name"].lower(): s["id"] for s in a.dnd_data.SKILLS}
        cand = [("skill", skills[sk.lower()]) if sk and sk.lower() in skills else ("ability", ab) for ab, sk in opts]
        return max(cand, key=lambda kr: (a.roll_spec(ch["calc"], *kr) or ("", -99))[1])

    def add_exhaustion(cid, r, notes):
        """Провал проверки Телосложения после лишнего рывка: уровень истощения бегущему (и герою в его листе)."""
        r["exh"] = max(0, min(6, r.get("exh", 0) + 1))
        if r["exh"] >= 5:
            r["out"] = True
        if r.get("key", "").startswith("pc:"):
            chid = int(r["key"][3:])
            st = a.load_char_state(chid)
            st["exhaustion"] = min(6, int(st.get("exhaustion") or 0) + 1)
            a.save_char_state(chid, st)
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
        if total < (dc or DASH_DC):
            notes.append(f"🏃 {r['name']}: проверка Телосложения {total} — провал")
            add_exhaustion(cid, r, notes)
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
        """Погоня без поля: start, move, dash, exh, out, comp, hide, round, terrain, end."""
        a.get_campaign(cid)
        f = request.form
        act, d = f.get("action"), load(cid)
        snap = a.Snapshot()
        back = redirect(url_for("party", cid=cid) + "#combat")
        if act == "start":
            chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,))}
            gap = max(5, min(2000, f.get("gap", type=int) or 60))
            runners, n = [], 0
            for v in f.getlist("pc"):
                if not v.isdigit() or int(v) not in chars:
                    continue
                ch = chars[int(v)]
                side = "quarry" if f.get(f"side_pc_{v}") == "quarry" else "pursuer"
                con = next((a.dnd_data.mod(x["score"]) for x in ch["calc"]["abilities"] if x["id"] == "con"), 0)
                n += 1
                runners.append({"id": n, "key": f"pc:{ch['id']}", "owner": ch["owner_id"], "name": ch["name"], "side": side,
                                "pos": start_pos(f.get(f"pos_pc_{v}"), side, gap), "speed": int(ch["calc"].get("speed") or 30), "free": free_dashes(con),
                                "dashes": 0, "exh": 0, "out": False, "pp": int(ch["calc"].get("passive") or 10), "con": con})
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
                    walk = int(re.search(r"(\d+)", (mon or {}).get("speed") or "30").group(1))
                    from turntables.monsters_plus import passive_perception
                    runners.append({"id": n, "key": "", "owner": None, "name": name + (f" {k + 1}" if count > 1 else ""), "side": side,
                                    "pos": start_pos((f.getlist("foe_pos") + [""] * 99)[i], side, gap), "speed": walk, "free": free_dashes(con),
                                    "dashes": 0, "exh": 0, "out": False, "pp": passive_perception(mon) if mon else 10, "con": con})
            if not any(r["side"] == "quarry" for r in runners) or not any(r["side"] == "pursuer" for r in runners):
                flash("Для погони нужны хотя бы один беглец и один преследователь.", "error")
                return back
            d = {"on": True, "terrain": f.get("terrain") if f.get("terrain") in VC.TERRAINS else "city", "round": 1, "runners": runners, "last": None}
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
        elif act == "terrain" and f.get("terrain") in VC.TERRAINS:
            d["terrain"] = f.get("terrain")
        else:
            r = next((x for x in d["runners"] if x["id"] == f.get("id", type=int)), None)
            if r is None:
                abort(404)
            if act in ("move", "dash"):
                step = r["speed"] * (2 if act == "dash" else 1)
                r["pos"] += step
                if act == "dash":
                    r["dashes"] += 1
                    if r["dashes"] > r["free"]:          # сверх бесплатных — проверка Телосложения Сл 10, провал — истощение (1.3)
                        ch = a.get_character(int(r["key"][3:])) if r.get("key", "").startswith("pc:") else None
                        asked = ask_roll(cid, ch, "ability", "con", DASH_DC, f"Погоня: рывок сверх бесплатных ({r['dashes']} из {r['free']}). Провал — уровень истощения.",
                                         {"chase_exh": r["id"]}) if ch else None
                        if asked:
                            r["con_wait"] = True
                            flash(f"{r['name']}: рывок сверх бесплатных — у игрока окно проверки Телосложения Сл {DASH_DC}.", "ok")
                        else:
                            r["con_due"] = True
                            flash(f"{r['name']}: рывок сверх бесплатных — впишите к20 проверки Телосложения в строке.", "ok")
                d["ask"] = {"id": r["id"], "name": r["name"]}      # конец хода бегущего — «Осложнение: попросить к20»
            elif act == "exh":
                notes = []
                add_exhaustion(cid, r, notes)
                a.log_event(cid, notes, kind="combat")
            elif act == "con":             # проверка Телосложения существа после лишнего рывка: к20 + Тел против Сл 10
                roll = f.get("con_roll", type=int)
                if roll is None or not 1 <= roll <= 20:
                    flash("Проверка Телосложения: впишите число от 1 до 20.", "error")
                    return back
                r.pop("con_due", None)
                total, notes = roll + int(r.get("con") or 0), []
                notes.append(f"🏃 {r['name']}: проверка Телосложения {total} — " + ("провал" if total < DASH_DC else "выдержана"))
                if total < DASH_DC:
                    add_exhaustion(cid, r, notes)
                a.log_event(cid, notes, kind="combat")
            elif act == "noask":
                d["ask"] = None
            elif act == "out":
                r["out"] = not r.get("out")
            elif act == "comp":
                roll = f.get("roll", type=int)
                if roll is None or not 1 <= roll <= 20:
                    flash("Осложнение: впишите число от 1 до 20.", "error")
                    return back
                text = VC.complication(d.get("terrain", "city"), roll) or "Без осложнений."
                d["last"] = {"who": r["name"], "roll": roll, "text": text, "rid": r["id"], "n": int((d.get("last") or {}).get("n") or 0) + 1}
                d["ask"] = None
                m = AB_RX.search(text)
                save_m = m if m and m.group(1).lower().startswith("спасбросок") else None
                if r.get("key", "").startswith("pc:") and f.get("open") == "1":      # спасбросок или проверка героя — окном у игрока
                    chk = None if save_m else check_options(text)
                    if save_m:
                        a.group_save_create(cid, "", "Погоня", f"Осложнение погони: {r['name']}", AB[save_m.group(2)], int(save_m.group(3)), False, [], "", "",
                                            [r["key"]], False)
                    elif chk:              # проверка навыка или характеристики (1.3): из вариантов — лучший для героя
                        ch = a.get_character(int(r["key"][3:]))
                        label = ask_roll(cid, ch, *best_check(ch, chk[0]), chk[1], f"Осложнение погони: {text}", {"chase": r["id"]})
                        if label:
                            d["last"]["asked"] = label
                a.log_event(cid, f"🏃 Осложнение у {r['name']} (к20: {roll}): {text}", kind="combat")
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
