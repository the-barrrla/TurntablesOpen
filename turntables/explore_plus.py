"""Исследование: «Кто заметил» и ловушки без поля (1.14), групповые проверки (1.38),
готовые числа в листе (1.39), отношения НПС (1.24).

- «Скрытое в сцене» на «Отряде» у Мастера: тип, Сл обнаружения, текст для заметивших (у ловушки — Сл обезвреживания
  и эффект). Сразу видно, кто заметил по пассивному Восприятию («Заметили: Лира (17). Не заметили: Борин (11)»);
  текст сразу уходит заметившим тайным посланием (только им; кто заметил позже — «Сообщить заметившим»);
  у ловушки «Сработала» — спасброски по области для выбранных героев.
- «Групповая» в «Броске»: «Успех: справились 3 из 5» (успех, если справилась хотя бы половина). «Скрытность отряда
  против…» — сравнение с пассивным Восприятием выбранных врагов и НПС кампании, кто замечен; итог передаётся во «Внезапность».
  У НПС пассивное Восприятие — своё число или из статблока бестиария (карточка НПС, только Мастеру).
- Блок «Тело» в листе: прыжки, грузоподъёмность, толкать и тащить, задержка дыхания, удушье, урон от падения —
  с «Откуда это число».
- Отношение НПС к каждому герою: «Враждебен / Безразличен / Дружелюбен», изменение с причиной и номером сессии;
  в «Броске» — подсказка Сл просьбы по ступени отношения.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json

from flask import abort, flash, redirect, request, url_for

from turntables import explain
from turntables import inventory
from turntables import combat_rules as CR
from turntables import rule_nums as RN
from turntables import trap_rules as TR

SCHEMA = """
CREATE TABLE IF NOT EXISTS scene_secrets (       -- «Скрытое в сцене» без поля
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'open',
    created_at  TEXT NOT NULL
);
"""
TRAPS = ("trap", "hazard")          # у них есть спасбросок, урон и «Сработала»
SECRET_KINDS = {"trap": "Ловушка", "hazard": "Опасность", "cache": "Тайник", "door": "Тайная дверь", "ambush": "Засада", "harm": "Болезнь или яд", "other": "Другое"}
ATTITUDES = {"hostile": "Враждебен", "indifferent": "Безразличен", "friendly": "Дружелюбен"}
ATTITUDE_FIELD = {"hostile": "Враждебно", "indifferent": "Безразлично", "friendly": "Дружелюбно"}   # поле «Отношение к отряду»


def request_dc(n=RN.BOOK):
    """Сл просьбы по ступени отношения (Руководство Мастера, «Социальное взаимодействие») — своими словами; числа — кампании."""
    return {
        "friendly": [("без риска и жертв", 0), ("небольшой риск или жертва", n["ask_f1"]), ("серьёзный риск или жертва", n["ask_f2"])],
        "indifferent": [("без риска и жертв", n["ask_i1"]), ("небольшой риск или жертва", n["ask_i2"]), ("серьёзный риск или жертва", None)],
        "hostile": [("помочь хоть чем-то", n["ask_h1"]), ("небольшой риск или жертва", None), ("серьёзный риск или жертва", None)],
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


def body_numbers(calc, feats=(), notes_on=None, jump=False, nums=RN.BOOK):
    """Числа тела героя: [(название, значение, E-пояснение)]. jump — на герое действует «Прыжок»: прыжки ×3; nums — числа правил."""
    base, cm, pm, fall, most = nums["jump_hi"], nums["carry"], nums["push"], nums["fall_ft"], nums["fall_max"]
    sc = {a["id"]: a["score"] for a in calc["abilities"]}
    mod = lambda k: (sc[k] - 10) // 2  # noqa: E731
    more, why = inventory.carry_boost(calc)            # большой размер или особенность расы: вдвое — то же число, что в «Снаряжении»
    athlete = "athlete" in set(feats or ())
    out = []
    k = 3 if jump else 1
    long_run = sc["str"] * k
    tail = ([["«Прыжок» (действует): ×3", f"{sc['str']} × 3 = {long_run} фт."]] if jump else [])
    out.append(("Прыжок в длину", f"{long_run} фт. с разбега, {long_run // 2} фт. с места", explain.E("Прыжок в длину", [
        ["Сила", sc["str"]], ["С разбега (10 фт.)" if not athlete else "С разбега (5 фт., Атлет)", f"{sc['str']} фт."]] + tail +
        [["С места (половина)", f"{long_run // 2} фт."]], "Действует «Прыжок»: расстояние утроено, пока не кончится заклинание." if jump
        else "«Прыжок» утраивает расстояние на минуту.")))
    hi0 = max(0, base + mod("str"))
    hi = hi0 * k
    out.append(("Прыжок в высоту", f"{hi} фт. с разбега, {hi // 2} фт. с места", explain.E("Прыжок в высоту", [
        [f"{base} + модификатор Силы", f"{base} {'+' if mod('str') >= 0 else '−'} {abs(mod('str'))} = {hi0} фт."]] +
        ([["«Прыжок» (действует): ×3", f"{hi0} × 3 = {hi} фт."]] if jump else []) + [["С места (половина)", f"{hi // 2} фт."]],
        "Дотянуться можно ещё на полтора своих роста вверх.")))
    carry = sc["str"] * cm * more
    out.append(("Грузоподъёмность", f"{carry} фнт.", explain.E("Грузоподъёмность", [
        [f"Сила × {cm}", sc["str"] * cm]] + ([[f"×{more}: {why}", carry]] if more > 1 else []))))
    push = sc["str"] * pm * more
    out.append(("Толкать, тащить, поднять", f"{push} фнт.", explain.E("Толкать, тащить, поднять", [
        [f"Сила × {pm}", sc["str"] * pm]] + ([[f"×{more}: {why}", push]] if more > 1 else []), "Если груз больше грузоподъёмности, скорость 5 фт.")))
    breath = nums["breath"] + mod("con")
    out.append(("Задержка дыхания", f"{breath} мин." if breath >= 1 else "30 с", explain.E("Задержка дыхания", [
        [f"{nums['breath']} + модификатор Телосложения", f"{breath} мин."], ["Не меньше", "30 секунд"]])))
    rounds = max(1, mod("con"))
    out.append(("Удушье", f"{rounds} р. до 0 хитов", explain.E("Удушье", [
        ["Раундов после того, как кончилось дыхание", f"модификатор Телосложения, не меньше 1 = {rounds}"]], "Затем хиты падают до 0, нужна стабилизация.")))
    out.append(("Падение", f"1к6 за каждые {fall} фт., не больше {most}к6", explain.E("Урон от падения", [
        [f"1к6 дробящего за каждые {fall} фт.", ""], ["Наибольший урон", f"{most}к6 ({fall * most} фт.)"]], "Падает ничком, если не избежал урона.")))
    return out


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals.update(secret_kinds=SECRET_KINDS, trap_rules=TR, dtype_names=CR.DTYPE_RU)
    app.jinja_env.globals["attitude_names"] = ATTITUDES
    app.jinja_env.globals["request_dc"] = lambda cid: request_dc(a.campaign_rules(cid)["nums"])
    app.jinja_env.globals["fall_nums"] = lambda cid: {k: a.campaign_rules(cid)["nums"]["fall_" + k] for k in ("ft", "max")}          # калькулятор падения у «вида урона»

    def jump_on(ch):
        """На герое действует «Прыжок» (метка заклинания, turntables/spell_effects.py) и срок по часам мира не вышел."""
        st = a.load_char_state(ch["id"])
        jm = [m for m in st.get("marks") or [] if m.get("k") == "spell" and m.get("sp") == "jump"]
        if not jm:
            return False
        r = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (ch.get("campaign_id"),)).fetchone()
        wt = r["world_time"] if r else None
        return any(m.get("ends") is None or wt is None or wt < m["ends"] for m in jm)

    a.jump_on = jump_on
    app.jinja_env.globals["body_numbers"] = lambda ch: body_numbers(ch["calc"], ch["calc"].get("feat_ids") or [], jump=jump_on(ch),
                                                                    nums=a.campaign_rules(ch.get("campaign_id"))["nums"])

    # ---------------- «Скрытое в сцене» ----------------
    def heroes(cid):
        return [ch for ch in a.load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL", (cid,)) if ch["status"] == "alive"]

    def view(cid):
        out = []
        hs, nums = heroes(cid), a.campaign_rules(cid)["nums"]
        for r in get_db().execute("SELECT * FROM scene_secrets WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,)):
            d = json.loads(r["data"] or "{}")
            seen, unseen = [], []
            for ch in hs:
                pp = TR.passive(ch["calc"], d.get("find"), d.get("fast"))
                (seen if d["dc"] and pp >= d["dc"] else unseen).append({"id": ch["id"], "name": ch["name"], "pp": pp, "owner": ch["owner_id"]})
            told = set(d.get("told_to") or ([h["id"] for h in seen] if d.get("told") else []))
            harm = a.aff_scene_one(cid, d.get("harm"), d.get("title")) if d.get("kind") == "harm" else None
            trap = {"line": TR.effect(d, nums), "parts": TR.parts(d, nums), "cond": TR.cond_name(d)} if d.get("kind") in TRAPS else None
            out.append(dict(d, id=r["id"], kind_name=SECRET_KINDS.get(d.get("kind"), ""), seen=seen, unseen=unseen, harm_is=harm, trap=trap,
                            untold=[h for h in seen if h["id"] not in told]))
        return out

    def tell(cid, sid, d, heroes_):
        """Текст скрытого — тайным посланием игрокам заметивших героев (кому ещё не сообщали). Сколько героев узнало."""
        db = get_db()
        heroes_ = [h for h in heroes_ if h["id"] not in set(d.get("told_to") or [])]
        to = sorted({h["owner"] for h in heroes_ if h.get("owner")})
        if not to or not d.get("text"):
            return 0
        mid = db.execute("INSERT INTO gm_messages (campaign_id, batch, body, style, sign, vanish, typewriter, sound, created_at)"
                         " VALUES (?, ?, ?, 'whisper', '', 0, 0, 1, ?)", (cid, f"secret-{sid}", d["text"], a.now())).lastrowid
        db.executemany("INSERT INTO gm_message_to (message_id, user_id) VALUES (?, ?)", [(mid, u) for u in to])
        d["told"] = True
        d["told_to"] = sorted(set(d.get("told_to") or []) | {h["id"] for h in heroes_})
        db.execute("UPDATE scene_secrets SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), sid))
        a.log_event(cid, "✉ Заметившим («" + (d.get("title") or SECRET_KINDS[d["kind"]]) + "»): " + ", ".join(h["name"] for h in heroes_),
                    kind="scene", gm_only=True)
        a.bump(cid)
        return len(heroes_)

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
            if not dc and f.get("kind") not in ("harm", "hazard"):          # болезнь, яд или тонкий лёд часто не заметить вовсе
                flash("Укажите Сл обнаружения.", "error")
                return back
            d = {"kind": f.get("kind") if f.get("kind") in SECRET_KINDS else "other", "dc": dc, "fast": bool(f.get("fast")),
                 "title": " ".join((f.get("title") or "").split())[:100], "text": (f.get("text") or "").strip()[:750]}
            if f.get("find") == "inv":
                d["find"] = "inv"
            if d["kind"] in TRAPS:
                word = lambda k, n=20: " ".join((f.get(k) or "").split())[:n]  # noqa: E731
                num = lambda k, hi: max(0, min(hi, f.get(k, type=int) or 0))  # noqa: E731
                ab = f.get("ab") if f.get("ab") in a.tracker.SAVE_ABILITIES or f.get("ab") == "none" else "dex"
                d.update(disarm=num("disarm", 40) or None, how="magic" if f.get("how") == "magic" else "mech", ab=ab, save_dc=num("save_dc", 40) or dc,
                         ok=f.get("ok") if f.get("ok") in TR.ON_OK else "half" if f.get("half") else "none", dmg=word("dmg"), dt=word("dt"),
                         dmg2=word("dmg2"), dt2=word("dt2"), depth=num("depth", 5000), cond=f.get("cond") if f.get("cond") in a.dnd_data.CONDITIONS_BY_ID else "",
                         note=(f.get("note") or "").strip()[:1450])
                if ab != "none" and not d["save_dc"]:
                    flash("Укажите Сл спасброска или выберите «без спасброска».", "error")
                    return back
            if d["kind"] == "harm":
                d["harm"] = f.get("harm") if a.aff_scene_one(cid, f.get("harm"), "") else ""
                if not d["harm"]:
                    flash("Выберите болезнь или яд.", "error")
                    return back
            sid = db.execute("INSERT INTO scene_secrets (campaign_id, data, created_at) VALUES (?, ?, ?)",
                             (cid, json.dumps(d, ensure_ascii=False), a.now())).lastrowid
            a.log_event(cid, f"Скрытое в сцене: {SECRET_KINDS[d['kind']].lower()} «{d['title'] or '—'}»" + (f", Сл {dc}" if dc else ""), kind="scene", gm_only=True)
            sec = next((s for s in view(cid) if s["id"] == sid), None)
            if sec and sec["seen"]:          # текст заметившим — сразу, тайным посланием только им
                tell(cid, sid, d, sec["seen"])
            db.commit()
            return back
        r = db.execute("SELECT * FROM scene_secrets WHERE id = ? AND campaign_id = ?", (f.get("id", type=int), cid)).fetchone()
        if r is None:
            abort(404)
        d = json.loads(r["data"] or "{}")
        sec = next((s for s in view(cid) if s["id"] == r["id"]), None)
        if act == "tell":                    # кто заметил позже (новый герой, выросло Восприятие) — им тоже
            if not tell(cid, r["id"], d, sec["untold"]):
                flash("Новых заметивших нет или нет текста для них.", "error")
                return back
        elif act == "trigger" and d.get("kind") in TRAPS:
            keys = [f"pc:{x}" for x in f.getlist("pc") if x.isdigit()] or [f"pc:{h['id']}" for h in sec["seen"] + sec["unseen"]]
            types = [p[1] for p in sec["trap"]["parts"]] or [TR.dt_id(d.get("dt"))]
            got = [(max(0, f.get("amount" + (str(i + 1) if i else ""), type=int) or 0), t) for i, t in enumerate(types)]
            parts, what = [{"n": n, "dt": t} for n, t in got if n], SECRET_KINDS[d["kind"]]
            ok = TR.on_ok(d)
            a.group_save_create(cid, "", what, f"{what}: " + (d.get("title") or "сработала"), d.get("ab", "dex"), d.get("save_dc") or d["dc"],
                                ok == "half", parts, ", ".join(dict.fromkeys(CR.DTYPE_RU[p["dt"]] for p in parts if p["dt"])), d.get("cond", ""), keys,
                                d.get("how") == "magic", keep=ok == "full", nosave=d.get("ab") == "none")
            a.log_event(cid, f"⚠ {what} «" + (d.get("title") or "—") + "» сработала", kind="action")
        elif act == "disarm" and d.get("kind") in TRAPS:
            ch = next((h for h in heroes(cid) if h["id"] == f.get("hero", type=int)), None)
            if ch is None or not d.get("disarm"):
                flash("Выберите героя; у ловушки должна быть Сл обезвреживания.", "error")
                return back
            if d.get("how") == "magic":          # магическую ловушку разбирает знание магии, а не отмычки
                bonus, how, label = (a.check_lookup(ch, "sk:arcana") or {}).get("bonus_n") or 0, "Магия", "Проверка: Интеллект (Магия)"
            else:
                (bonus, how), label = disarm_bonus(ch["calc"]), "Проверка: Ловкость"
            rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                             (cid, label, "", d["disarm"], f"Обезвредить «{d.get('title') or 'ловушку'}» ({how})", a.now())).lastrowid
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
        why = " ".join((request.form.get("why") or "").split())[:200]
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
            out.append({"id": r["id"], "name": r["name"], "att": k, "att_name": ATTITUDES[k], "rows": request_dc(a.campaign_rules(cid)["nums"])[k],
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
        """Выбранные враги для «Скрытности отряда против…»: отмеченные в бою и НПС + вписанные («Гоблин ×2, Часовой 14»).
        Только при отмеченной «Скрытности»: без неё блок скрыт, и оставшиеся в нём отметки не считаются."""
        if "skill:stealth" not in f.getlist("check"):
            return []
        vs = [{"name": v["name"], "pp": v["pp"]} for v in vs_choices(cid) if str(v["id"]) in f.getlist("vs")]
        return vs + parse_vs(f.get("vs_names"), find_pp)

    a.roll_vs_from_form = vs_from_form

    def vs_choices(cid):
        """Кого сравнивать в «Скрытности отряда против…»: враги идущего боя и НПС кампании — с пассивным Восприятием.
        НПС: в сцене — всегда (без числа — 10), остальные — если Мастер задал число или статблок."""
        from turntables.monsters_plus import passive_perception
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        out = []
        if cb:
            for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy' AND monster != ''", (cb["id"],)):
                mon = a.bestiary.get(r["monster"], get_db())
                if mon:
                    out.append({"id": r["id"], "name": r["name"], "pp": passive_perception(mon)})
        for r in get_db().execute("SELECT id, name, data, in_scene FROM npcs WHERE campaign_id = ? AND companion = 0 ORDER BY in_scene DESC, name", (cid,)):
            pp, how = npc_pp(json.loads(r["data"] or "{}"))
            if pp is None and not r["in_scene"]:
                continue
            out.append({"id": f"npc:{r['id']}", "name": r["name"], "pp": pp if pp is not None else 10, "npc": True,
                        "how": how or "не задано, по умолчанию", "scene": bool(r["in_scene"])})
        return out

    def npc_pp(d):
        """Пассивное Восприятие НПС: (число, откуда) — своё число или из статблока бестиария; (None, '') — не задано."""
        from turntables.monsters_plus import passive_perception
        if isinstance(d.get("pp"), int):
            return d["pp"], ""
        if isinstance(d.get("pal_pp"), int):          # напарник: с его навыками и мастерством (turntables/sidekicks.py)
            return d["pal_pp"], "лист напарника"
        mon = a.bestiary.get(d["statblock"], get_db()) if d.get("statblock") else None
        return (passive_perception(mon), "статблок «" + mon["name"] + "»") if mon else (None, "")

    app.jinja_env.globals["npc_pp"] = npc_pp
    app.jinja_env.globals["bestiary_name"] = lambda ref: ((a.bestiary.get(ref, get_db()) or {}).get("name") or "") if ref else ""

    @app.route("/npc/<int:nid>/perception", methods=["POST"])
    @a.admin_required
    def npc_perception(nid):
        """Пассивное Восприятие НПС для «Скрытности отряда против…»: своё число или статблок из бестиария (по имени)."""
        db = get_db()
        row = db.execute("SELECT * FROM npcs WHERE id = ?", (nid,)).fetchone()
        if row is None:
            abort(404)
        data = json.loads(row["data"] or "{}")
        raw, name = (request.form.get("pp") or "").strip(), " ".join((request.form.get("statblock") or "").split())
        mode = request.form.get("mode")          # «Из бестиария» или «Своё число»: второе поле скрыто, но уходит с формой
        if mode == "stat":
            raw = ""
        elif mode == "own":
            name = ""
        data.pop("pp", None)
        data.pop("statblock", None)
        if raw:
            if not raw.isdigit() or not 1 <= int(raw) <= 40:
                flash("Пассивное Восприятие — число от 1 до 40.", "error")
                return redirect(url_for("npc_view", nid=nid) + "#perception")
            data["pp"] = int(raw)
        if name:
            key = name.replace("★", "").strip().lower()
            p = next((p for p in a.bestiary.picker(db) if p["name"].replace("★", "").strip().lower() == key), None)
            if p is None:
                flash(f"В бестиарии нет «{name}».", "error")
                return redirect(url_for("npc_view", nid=nid) + "#perception")
            data["statblock"] = p["ref"]
        db.execute("UPDATE npcs SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), a.now(), nid))
        db.commit()
        return redirect(url_for("npc_view", nid=nid) + "#perception")

    def party_stealth(cid):
        """Последняя «Скрытность отряда против…»: наименьший итог — во «Внезапность» окна «Начать бой»."""
        for r in get_db().execute("SELECT * FROM roll_requests WHERE campaign_id = ? AND closed = 0 AND meta LIKE '%\"vs\"%' ORDER BY id DESC LIMIT 1", (cid,)):
            tot = [t["rolled"] + t["bonus"] for t in get_db().execute("SELECT * FROM roll_request_to WHERE request_id = ?", (r["id"],)) if t["rolled"] is not None]
            return min(tot) if tot else None
        return None

    app.jinja_env.globals["party_stealth_last"] = party_stealth
