"""Исследование: «Кто заметил» и ловушки без поля (1.14), групповые проверки (1.38),
готовые числа в листе (1.39), отношения НПС (1.24).

- «Скрытое в сцене» на «Отряде» у Мастера: тип, Сл обнаружения, текст для заметивших (у ловушки — Сл обезвреживания
  и эффект). Сразу видно, кто заметил по пассивному Восприятию («Заметили: Лира (17). Не заметили: Борин (11)»);
  «Сообщить заметившим» — тайное послание только им; у ловушки «Сработала» — спасброски по области для выбранных героев.
- «Групповая» в «Броске»: «Успех: справились 3 из 5» (успех, если справилась хотя бы половина). «Скрытность отряда
  против…» — сравнение с пассивным Восприятием выбранных врагов, кто замечен; итог передаётся во «Внезапность».
- Блок «Тело» в листе: прыжки, грузоподъёмность, толкать и тащить, задержка дыхания, удушье, урон от падения —
  с «Откуда это число».
- Отношение НПС к каждому герою: «Враждебен / Безразличен / Дружелюбен», изменение с причиной и номером сессии;
  в «Броске» — подсказка Сл просьбы по ступени отношения.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json

from flask import abort, flash, redirect, request, url_for

from turntables import explain

SCHEMA = """
CREATE TABLE IF NOT EXISTS scene_secrets (       -- «Скрытое в сцене» без поля
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'open',
    created_at  TEXT NOT NULL
);
"""
SECRET_KINDS = {"trap": "Ловушка", "cache": "Тайник", "door": "Тайная дверь", "ambush": "Засада", "other": "Другое"}
ATTITUDES = {"hostile": "Враждебен", "indifferent": "Безразличен", "friendly": "Дружелюбен"}
ATTITUDE_FIELD = {"hostile": "Враждебно", "indifferent": "Безразлично", "friendly": "Дружелюбно"}   # поле «Отношение к отряду»
# Сл просьбы по ступени отношения (Руководство Мастера, «Социальное взаимодействие») — своими словами
REQUEST_DC = {
    "friendly": [("без риска и жертв", 0), ("небольшой риск или жертва", 10), ("серьёзный риск или жертва", 20)],
    "indifferent": [("без риска и жертв", 10), ("небольшой риск или жертва", 20), ("серьёзный риск или жертва", None)],
    "hostile": [("помочь хоть чем-то", 20), ("небольшой риск или жертва", None), ("серьёзный риск или жертва", None)],
}


def attitude_from_text(text):
    """Старое текстовое поле «Отношение к отряду» → ступень: «Недружелюбно» — враждебен, «Доверительно» — дружелюбен."""
    t = (text or "").strip().lower()
    if not t:
        return ""
    if t.startswith(("враж", "недруж")):
        return "hostile"
    if t.startswith(("друж", "полож", "довер", "предан")):
        return "friendly"
    return "indifferent"


def parse_vs(text, find):
    """«Гоблин ×2, Часовой 14» → [{name, pp}]: число в конце — пассивное Восприятие, иначе — из бестиария (find(name) → pp)."""
    out = []
    for part in (text or "").replace(";", ",").split(","):
        part = " ".join(part.split())
        if not part:
            continue
        n = 1
        for sep in ("×", "x", "х"):
            head, _, tail = part.rpartition(" " + sep)
            if head and tail.strip().isdigit():
                part, n = head.strip(), max(1, min(10, int(tail)))
                break
        words = part.split()
        pp = int(words[-1]) if len(words) > 1 and words[-1].isdigit() else None
        name = " ".join(words[:-1]) if pp is not None else part
        if pp is None:
            pp = find(name)
        if pp is None:
            continue
        out += [{"name": name + (f" {k + 1}" if n > 1 else ""), "pp": pp} for k in range(n)]
    return out[:20]


def disarm_bonus(calc):
    """Обезвредить ловушку: Ловкость + бонус мастерства за воровские инструменты (×2 с компетентностью плута)."""
    dex = next((x["score"] for x in calc["abilities"] if x["id"] == "dex"), 10)
    owned = ((calc.get("proficiencies") or {}).get("owned") or {}) if isinstance(calc.get("proficiencies"), dict) else {}
    expert = any(t.get("id") == "tool:thieves-tools" for t in calc.get("tool_expertise") or [])
    prof = int(calc.get("prof") or 2) * (2 if expert else 1) if "tool:thieves-tools" in owned or expert else 0
    how = ("воровские инструменты, компетентность" if expert else "воровские инструменты") if prof else "без владения инструментами"
    return (dex - 10) // 2 + prof, how


def group_result(passes):
    """Групповая проверка: успех, если справилась хотя бы половина. passes — [True/False/None]."""
    done = [p for p in passes if p is not None]
    ok = sum(1 for p in done if p)
    return {"ok": ok, "total": len(passes), "done": len(done), "success": bool(passes) and ok * 2 >= len(passes) and len(done) == len(passes)}


def body_numbers(calc, feats=(), notes_on=None):
    """Числа тела героя: [(название, значение, E-пояснение)]."""
    sc = {a["id"]: a["score"] for a in calc["abilities"]}
    mod = lambda k: (sc[k] - 10) // 2  # noqa: E731
    size = ((calc.get("race") or {}).get("size") or "Средний").lower()
    big = size.startswith(("большой", "огром")) or any("Мощное телосложение" in (t[0] if isinstance(t, (list, tuple)) else "")
                                                           for t in (calc.get("race") or {}).get("traits") or [])
    athlete = "athlete" in set(feats or ())
    out = []
    long_run = sc["str"]
    out.append(("Прыжок в длину", f"{long_run} фт. с разбега, {long_run // 2} фт. с места", explain.E("Прыжок в длину", [
        ["Сила", sc["str"]], ["С разбега (10 фт.)" if not athlete else "С разбега (5 фт., Атлет)", f"{long_run} фт."],
        ["С места (половина)", f"{long_run // 2} фт."]], "«Прыжок» утраивает расстояние на минуту.")))
    hi = max(0, 3 + mod("str"))
    out.append(("Прыжок в высоту", f"{hi} фт. с разбега, {hi // 2} фт. с места", explain.E("Прыжок в высоту", [
        ["3 + модификатор Силы", f"3 {'+' if mod('str') >= 0 else '−'} {abs(mod('str'))} = {hi} фт."], ["С места (половина)", f"{hi // 2} фт."]],
        "Дотянуться можно ещё на полтора своих роста вверх.")))
    carry = sc["str"] * 15 * (2 if big else 1)
    out.append(("Грузоподъёмность", f"{carry} фнт.", explain.E("Грузоподъёмность", [
        ["Сила × 15", sc["str"] * 15]] + ([["×2 за большой размер или «Мощное телосложение»", carry]] if big else []))))
    push = sc["str"] * 30 * (2 if big else 1)
    out.append(("Толкать, тащить, поднять", f"{push} фнт.", explain.E("Толкать, тащить, поднять", [
        ["Сила × 30", sc["str"] * 30]] + ([["×2 за размер", push]] if big else []), "Если груз больше грузоподъёмности, скорость 5 фт.")))
    breath = 1 + mod("con")
    out.append(("Задержка дыхания", f"{breath} мин." if breath >= 1 else "30 с", explain.E("Задержка дыхания", [
        ["1 + модификатор Телосложения", f"{breath} мин."], ["Не меньше", "30 секунд"]])))
    rounds = max(1, mod("con"))
    out.append(("Удушье", f"{rounds} р. до 0 хитов", explain.E("Удушье", [
        ["Раундов после того, как кончилось дыхание", f"модификатор Телосложения, не меньше 1 = {rounds}"]], "Затем хиты падают до 0, нужна стабилизация.")))
    out.append(("Падение", "1к6 за каждые 10 фт., не больше 20к6", explain.E("Урон от падения", [
        ["1к6 дробящего за каждые 10 футов", ""], ["Наибольший урон", "20к6 (200 футов)"]], "Падает ничком, если не избежал урона.")))
    return out


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["secret_kinds"] = SECRET_KINDS
    app.jinja_env.globals["attitude_names"] = ATTITUDES
    app.jinja_env.globals["request_dc"] = REQUEST_DC
    app.jinja_env.globals["body_numbers"] = lambda ch: body_numbers(ch["calc"], ch["calc"].get("feat_ids") or [])

    # ---------------- «Скрытое в сцене» ----------------
    def heroes(cid):
        return [ch for ch in a.load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL", (cid,)) if ch["status"] == "alive"]

    def view(cid):
        out = []
        hs = heroes(cid)
        for r in get_db().execute("SELECT * FROM scene_secrets WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,)):
            d = json.loads(r["data"] or "{}")
            pen = 5 if d.get("fast") else 0
            seen, unseen = [], []
            for ch in hs:
                pp = int(ch["calc"].get("passive") or 10) - pen
                (seen if pp >= d["dc"] else unseen).append({"id": ch["id"], "name": ch["name"], "pp": pp, "owner": ch["owner_id"]})
            out.append(dict(d, id=r["id"], kind_name=SECRET_KINDS.get(d.get("kind"), ""), seen=seen, unseen=unseen))
        return out

    app.jinja_env.globals["scene_secrets"] = lambda cid: view(cid) if a.is_admin() else []

    @app.route("/campaign/<int:cid>/secret", methods=["POST"])
    @a.admin_required
    def scene_secret(cid):
        """Добавить скрытое; «Сообщить заметившим»; «Сработала» (ловушка — спасброски по области); «Убрать»."""
        a.get_campaign(cid)
        db = get_db()
        f = request.form
        act = f.get("action", "add")
        back = redirect(url_for("party", cid=cid) + "#scene-secrets")
        if act == "add":
            raw = (f.get("dc") or "").strip()
            dc = min(40, int(raw)) if raw.isdigit() else 0
            if not dc:
                flash("Укажите Сл обнаружения.", "error")
                return back
            d = {"kind": f.get("kind") if f.get("kind") in SECRET_KINDS else "other", "dc": dc, "fast": bool(f.get("fast")),
                 "title": " ".join((f.get("title") or "").split())[:80], "text": (f.get("text") or "").strip()[:600]}
            if d["kind"] == "trap":
                d.update(disarm=f.get("disarm", type=int), ab=f.get("ab") if f.get("ab") in a.tracker.SAVE_ABILITIES else "dex",
                         save_dc=f.get("save_dc", type=int) or dc, dmg=" ".join((f.get("dmg") or "").split())[:20],
                         dt=" ".join((f.get("dt") or "").split())[:20], half=bool(f.get("half")))
            db.execute("INSERT INTO scene_secrets (campaign_id, data, created_at) VALUES (?, ?, ?)", (cid, json.dumps(d, ensure_ascii=False), a.now()))
            a.log_event(cid, f"Скрытое в сцене: {SECRET_KINDS[d['kind']].lower()} «{d['title'] or '—'}», Сл {dc}", kind="scene", gm_only=True)
            db.commit()
            return back
        r = db.execute("SELECT * FROM scene_secrets WHERE id = ? AND campaign_id = ?", (f.get("id", type=int), cid)).fetchone()
        if r is None:
            abort(404)
        d = json.loads(r["data"] or "{}")
        sec = next((s for s in view(cid) if s["id"] == r["id"]), None)
        if act == "tell":
            to = sorted({h["owner"] for h in sec["seen"]})
            if not to or not d.get("text"):
                flash("Заметивших нет или нет текста для них.", "error")
                return back
            mid = db.execute("INSERT INTO gm_messages (campaign_id, batch, body, style, sign, vanish, typewriter, sound, created_at)"
                             " VALUES (?, ?, ?, 'whisper', '', 0, 0, 1, ?)", (cid, f"secret-{r['id']}", d["text"], a.now())).lastrowid
            db.executemany("INSERT INTO gm_message_to (message_id, user_id) VALUES (?, ?)", [(mid, u) for u in to])
            d["told"] = True
            db.execute("UPDATE scene_secrets SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), r["id"]))
            a.log_event(cid, "✉ Заметившим («" + (d.get("title") or SECRET_KINDS[d["kind"]]) + "»): " + ", ".join(h["name"] for h in sec["seen"]),
                        kind="scene", gm_only=True)
            a.bump(cid)
        elif act == "trigger" and d.get("kind") == "trap":
            keys = [f"pc:{x}" for x in f.getlist("pc") if x.isdigit()] or [f"pc:{h['id']}" for h in sec["seen"] + sec["unseen"]]
            try:
                amount = int(f.get("amount") or 0)
            except ValueError:
                amount = 0
            from turntables import combat_rules as CR
            ids = CR.types_all(d.get("dt") or "")
            parts = [{"n": amount, "dt": ids[0] if ids else ""}] if amount else []
            a.group_save_create(cid, "", "Ловушка", "Ловушка: " + (d.get("title") or "сработала"), d.get("ab", "dex"), d.get("save_dc") or d["dc"],
                                d.get("half", True), parts, d.get("dt", ""), "", keys, False)
            a.log_event(cid, "⚠ Ловушка «" + (d.get("title") or "—") + "» сработала", kind="action")
        elif act == "disarm" and d.get("kind") == "trap":
            ch = next((h for h in heroes(cid) if h["id"] == f.get("hero", type=int)), None)
            if ch is None or not d.get("disarm"):
                flash("Выберите героя; у ловушки должна быть Сл обезвреживания.", "error")
                return back
            bonus, how = disarm_bonus(ch["calc"])
            rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                             (cid, "Проверка: Ловкость", "", d["disarm"], f"Обезвредить «{d.get('title') or 'ловушку'}» ({how})", a.now())).lastrowid
            db.execute("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", (rid, ch["id"], bonus))
            a.log_event(cid, f"🎲 {ch['name']} обезвреживает «{d.get('title') or 'ловушку'}» (Сл {d['disarm']}, {how})", kind="scene", gm_only=True)
            a.bump(cid)
        elif act == "close":
            db.execute("UPDATE scene_secrets SET status = 'closed' WHERE id = ?", (r["id"],))
        db.commit()
        return back

    # ---------------- отношения НПС ----------------
    @app.route("/npc/<int:nid>/attitude", methods=["POST"])
    @a.admin_required
    def npc_attitude(nid):
        """Отношение НПС к герою (или ко всему отряду): «Враждебен / Безразличен / Дружелюбен», с причиной — в историю."""
        db = get_db()
        row = db.execute("SELECT * FROM npcs WHERE id = ?", (nid,)).fetchone()
        if row is None:
            abort(404)
        data = json.loads(row["data"] or "{}")
        who, to = request.form.get("who", "all"), request.form.get("to", "")
        if to not in ATTITUDES:
            abort(400)
        att = data.setdefault("attitudes", {})
        before = att.get(who) or att.get("all") or ""
        att[who] = to
        ses = a.running_session(row["campaign_id"]) or a.last_session(row["campaign_id"])
        name = "отряду" if who == "all" else next((ch["name"] for ch in a.load_characters("c.id = ?", (int(who),))), "?") if who.isdigit() else "?"
        why = " ".join((request.form.get("why") or "").split())[:160]
        data.setdefault("attitude_log", []).append({"who": who, "name": name, "from": before, "to": to, "why": why,
                                                    "session": ses["number"] if ses else None, "at": a.now()})
        data["attitude_log"] = data["attitude_log"][-60:]
        if who == "all":
            data["attitude"] = ATTITUDE_FIELD[to]                # поле «Отношение к отряду» в карточке — то же
        db.execute("UPDATE npcs SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), a.now(), nid))
        a.log_event(row["campaign_id"], f"{row['name']}: отношение к {name} — {ATTITUDES[to].lower()}" + (f" ({why})" if why else ""),
                    kind="scene", gm_only=True)
        db.commit()
        return redirect(url_for("npc_view", nid=nid) + "#attitudes")

    def attitude_of(npc_data, ch_id=None):
        att = (npc_data or {}).get("attitudes") or {}
        return att.get(str(ch_id)) or att.get("all") or attitude_from_text((npc_data or {}).get("attitude"))

    app.jinja_env.globals["npc_attitude_of"] = attitude_of

    def npc_data_of(nid):
        r = get_db().execute("SELECT data FROM npcs WHERE id = ?", (nid,)).fetchone()
        return json.loads(r["data"] or "{}") if r else {}

    app.jinja_env.globals["npc_data_of"] = npc_data_of
    app.jinja_env.globals["campaign_heroes"] = heroes
    app.jinja_env.globals["attitude_targets"] = lambda cid: [("all", "Всему отряду")] + [(str(ch["id"]), ch["name"]) for ch in heroes(cid)]
    app.jinja_env.globals["monster_names"] = lambda: sorted({p["name"].replace("★", "").strip() for p in a.bestiary.picker(get_db())}, key=str.lower)

    def scene_requests(cid):
        """Для «Броска»: НПС в сцене, их отношение к отряду и Сл просьб по ступени (Убеждение, Обман, Запугивание)."""
        out = []
        for r in get_db().execute("SELECT id, name, data FROM npcs WHERE campaign_id = ? AND in_scene = 1 AND companion = 0"
                                  " ORDER BY name COLLATE NOCASE", (cid,)):
            d = json.loads(r["data"] or "{}")
            k = attitude_of(d) or "indifferent"
            per = {str(h): v for h, v in (d.get("attitudes") or {}).items() if h != "all" and v != k}
            out.append({"id": r["id"], "name": r["name"], "att": k, "att_name": ATTITUDES[k], "rows": REQUEST_DC[k],
                        "per": [(ch["name"], ATTITUDES[per[str(ch["id"])]]) for ch in heroes(cid) if str(ch["id"]) in per]})
        return out

    app.jinja_env.globals["scene_requests"] = lambda cid: scene_requests(cid) if a.is_admin() else []

    # ---------------- групповые проверки ----------------
    def group_rows(rows):
        """Для «Броска»: у групповых просьб — «Успех: справились 3 из 5»; у «Скрытности отряда против…» — кто замечен."""
        for r in rows:
            meta = json.loads(r.get("meta") or "{}") if isinstance(r, dict) else {}
            if r.get("grp"):
                res = group_result([t["pass"] for t in r["to"]])
                r["group"] = res
            vs = meta.get("vs") or []
            if vs:
                spotted = []
                for t in r["to"]:
                    if t.get("total") is None:
                        continue
                    by = [v["name"] for v in vs if t["total"] < v["pp"]]
                    if by:
                        spotted.append(f"{t['name']} (замечен: {', '.join(by)})")
                r["spotted"] = spotted
                done = [t["total"] for t in r["to"] if t.get("total") is not None]
                r["party_min"] = min(done) if done and len(done) == len(r["to"]) else None
        return rows

    a.roll_group_rows = group_rows
    app.jinja_env.globals["roll_vs_choices"] = lambda cid: vs_choices(cid)

    def find_pp(name):
        from turntables.monsters_plus import passive_perception
        key = name.replace("★", "").strip().lower()
        p = next((p for p in a.bestiary.picker(get_db()) if p["name"].replace("★", "").strip().lower() == key), None)
        mon = a.bestiary.get(p["ref"], get_db()) if p else None
        return passive_perception(mon) if mon else None

    def vs_from_form(cid, f):
        """Выбранные враги для «Скрытности отряда против…»: отмеченные в бою + вписанные («Гоблин ×2, Часовой 14»)."""
        vs = [{"name": v["name"], "pp": v["pp"]} for v in vs_choices(cid) if str(v["id"]) in f.getlist("vs")]
        return vs + parse_vs(f.get("vs_names"), find_pp)

    a.roll_vs_from_form = vs_from_form

    def vs_choices(cid):
        """Враги для «Скрытности отряда против…»: из идущего боя — с пассивным Восприятием."""
        from turntables.monsters_plus import passive_perception
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        out = []
        if cb:
            for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy' AND monster != ''", (cb["id"],)):
                mon = a.bestiary.get(r["monster"], get_db())
                if mon:
                    out.append({"id": r["id"], "name": r["name"], "pp": passive_perception(mon)})
        return out

    def party_stealth(cid):
        """Последняя «Скрытность отряда против…»: наименьший итог — во «Внезапность» окна «Начать бой»."""
        for r in get_db().execute("SELECT * FROM roll_requests WHERE campaign_id = ? AND closed = 0 AND meta LIKE '%\"vs\"%' ORDER BY id DESC LIMIT 1", (cid,)):
            tot = [t["rolled"] + t["bonus"] for t in get_db().execute("SELECT * FROM roll_request_to WHERE request_id = ?", (r["id"],)) if t["rolled"] is not None]
            return min(tot) if tot else None
        return None

    app.jinja_env.globals["party_stealth_last"] = party_stealth
