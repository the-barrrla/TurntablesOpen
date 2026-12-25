"""Инструменты и ломаемые предметы: что владение даёт у двери, стены или сундука.

Снос. Каменщик бьёт каменные постройки вдвое сильнее: атаки оружием, без броска и времени («Руководство Занатара», глава 2).
Слабое место. Каменщик ищет его в каменной постройке, плотник — в деревянном, стеклодув — в стекле (без броска). Нашли — любая атака
отряда бьёт предмет вдвое, пока его не сломают или не починят до целого. Попытка у предмета одна, вернуть её может только Мастер.
Ремонт. Кузнец чинит металл, жестянщик — что угодно: 10 хитов за час работы, жестянщик со Сл 15 — вдвое быстрее. Резчик по дереву и ткач
за короткий отдых чинят одну вещь целиком (turntables/tool_works.py). Игрок просит, решает Мастер: на карточке предмета или в «На решение»
(turntables/rulings.py, вид «tool»); часы мира при этом можно сдвинуть. Сломанное без разрешения Мастера не чинит никто.
Укрепление. Плотник за минуту укрепляет дверь или окно: Сл выбить растёт на 5, один раз. Материалы судит Мастер — та же просьба.
Магия. Сломанный магический предмет после ремонта цел, но уже не магический; «Починить» у самого Мастера магию оставляет.
Причин удвоить удар может быть несколько, но вместе они дают ×2, а не ×4 (решение Мастера). Порядок: сопротивление → ×2 → порог.

Дела героя у предмета считает jobs(); окно — templates/_break_tools.html, скрипт — static/tool-uses.js, раздел 5.
Подключение: install(app_module) после breakables и tool_uses. Прочность, удары и видимость считает breakables.py.
"""
import json
import re

from flask import abort, g, render_template, request, url_for

from turntables import rulings

MASON = "masons-tools"
WEAK = {"glass": "glassblowers-tools", "stone": MASON, "wood": "carpenters-tools"}          # материал: чей инструмент ищет слабое место
NO_ROLL = "glassblowers-tools"          # стеклодув находит без проверки
BOOK_DC = 15                            # Мастер убрал Сл у дела — как в книге
METAL = ("metal", "mithral", "adamant")
SMITH, TINKER, CARPENTER = "smiths-tools", "tinkers-tools", "carpenters-tools"
PER_HOUR, HOURS = 10, (1, 2, 4, 8)
REST_MATS = {"mendwood": "wood", "mendcloth": "cloth"}          # работа короткого отдыха: что чинит
REST_SIZES = ("", "tiny", "small", "medium")                    # дверь и телегу за час у костра не починить


def hours_text(n):
    return f"{n} {'час' if n % 10 == 1 and n != 11 else 'часа' if n % 10 in (2, 3, 4) and n not in (12, 13, 14) else 'часов'}"


def install(a):
    app, get_db = a.app, a.get_db

    def hero_of(akey, cid):
        """Герой этой кампании по ключу действующего; None — НПС, враг или напарник."""
        if not re.fullmatch(r"pc:\d+", akey or ""):
            return None
        ch = a.get_character(int(akey[3:]))
        return ch if ch["campaign_id"] == cid else None

    def owns(ch, eid):
        return bool(ch) and any(t["eid"] == eid for t in a.tool_owned(ch, []))

    # ------------------------------------------------------------------ двойной урон
    def ally(akey, cid):
        """Свой ли бьёт: слабое место отряд показал своим, врагам о нём знать неоткуда."""
        kind, _, ref = (akey or "").partition(":")
        if kind != "en":
            return True
        r = get_db().execute("SELECT * FROM combatants WHERE id = ?", (int(ref),)).fetchone() if ref.isdigit() else None
        return bool(r is not None and a.companion_owner(cid, r))

    def twice(akey, cid):
        """→ fn(предмет, атака ли оружием, атака ли вообще): за что удар удваивается («снос», «слабое место»…) или ''."""
        got = {}

        def know(name, fn):          # считаем только то, что понадобилось, и один раз за действие
            if name not in got:
                got[name] = fn()
            return got[name]

        def why(t, weapon, attack):
            if weapon and t["build"] and know("mason", lambda: owns(hero_of(akey, cid), MASON)):
                return "снос"
            if attack and t["weak"] and know("ally", lambda: ally(akey, cid)):
                return "слабое место"
            return "осадное чудовище" if know("siege", lambda: a.break_siege(akey, cid)) else ""

        return why

    a.break_twice = twice

    # ------------------------------------------------------------------ дела героя у предмета
    def deed(ch, tool, key, gm):
        """Строка окна броска для дела книги: ключ проверки у Мастера мог смениться вместе с характеристикой."""
        return next((r for k, r in a.tool_rows(ch, tool, gm=gm).items() if k.startswith("tl:") and k.endswith(":" + key)), None)

    def kit(ch, brief):
        """Инструменты, которыми герой владеет: {запись справочника: инструмент}. Для кнопок — один раз за запрос."""
        got = g.setdefault("_break_kit", {}) if brief else {}
        if ch["id"] not in got:
            got[ch["id"]] = {x["eid"]: x for x in reversed(a.tool_owned(ch, [] if brief else None))}
        return got[ch["id"]]

    def hurt(t):
        return t["broken"] or t["hp"] < t["hp_max"]

    def jobs(t, ch, brief=False):
        """Что герой может сделать инструментами: [{"id", "tool", …}]. brief — только есть ли что: без строк броска и сумки."""
        out, has = [], kit(ch, brief)
        weak = has.get(WEAK.get(t["mat"]))
        if weak and not t["broken"] and not t["weak"] and not t["weakno"] and (t["mat"] != "stone" or t["build"]):
            job = {"id": "weak", "tool": weak}
            if weak["eid"] != NO_ROLL:
                r = job["row"] = brief or deed(ch, weak["id"], "weak", a.is_admin())
                if r and not brief:          # в справочнике дело названо «…каменной стены», а перед героем может быть и сундук
                    job["row"] = dict(r, short="Найти слабое место", name=f"{weak['name']}: найти слабое место")
            if job.get("row", True):          # Мастер мог скрыть это дело от игроков
                out.append(job)
        mend = [has[x] for x in (TINKER, SMITH) if x in has and (x == TINKER or t["mat"] in METAL)] if hurt(t) else []
        if mend:
            job = {"id": "mend", "tool": mend[0], "tools": mend}
            if not brief:
                job.update(hours=HOURS, wait=asked(t["cid"], t["key"], ch["id"], "mend"), fire=t["mat"] in METAL,
                           fast=deed(ch, has[TINKER]["id"], "fast", a.is_admin()) if TINKER in has else None)
            out.append(job)
        if CARPENTER in has and t["door"] and not t["broken"] and not t["brace"]:
            out.append({"id": "brace", "tool": has[CARPENTER], "wait": None if brief else asked(t["cid"], t["key"], ch["id"], "brace")})
        return out

    # ------------------------------------------------------------------ просьбы к Мастеру
    def asks(cid, key=None):
        """Просьбы кампании, которые ждут Мастера: [{"id", "chid", "hero", "text", …}] — один раз за запрос."""
        got = g.setdefault("_break_asks", {})
        if cid not in got:
            got[cid] = [dict(rulings.jload(r["after"], {}), id=r["id"], chid=r["character_id"], hero=r["hero"], owner=r["owner_id"]) for r in get_db().execute(
                "SELECT r.*, c.name AS hero, c.owner_id FROM rulings r JOIN characters c ON c.id = r.character_id"
                " WHERE r.campaign_id = ? AND r.kind = 'tool' AND r.status = 'pending' ORDER BY r.id", (cid,))]
        return [q for q in got[cid] if key is None or q["key"] == key]

    def asked(cid, key, chid, job):
        return next((q for q in asks(cid, key) if q["chid"] == chid and q["job"] == job), None)

    def ask(cid, t, ch, spec):
        """Записать просьбу: она на карточке предмета у Мастера и в «На решение»."""
        rulings.submit(ch, [{"text": f"{t['name']}: {spec['text']}"}], "tool", spec["tool"], "b", after=dict(spec, key=t["key"], wt=a.get_campaign(cid)["world_time"]))
        g.pop("_break_asks", None)
        a.bump(cid)

    def after_hp(t, spec):
        """Сколько хитов станет у предмета, если сделать это сейчас."""
        if spec["job"] == "whole":
            return t["hp_max"]
        return min(t["hp_max"], t["hp"] + PER_HOUR * spec["hours"] * (2 if spec.get("fast") else 1))

    def facts(q, cid):
        """Просьба с числами для Мастера: было, станет, сдвинуть ли часы."""
        t = a.break_load(q["key"], cid)
        if t is None:
            return dict(q, gone=1)
        if q["job"] == "brace":
            return dict(q, name=t["name"], dc=t["dc"], clock=None)
        wt = a.get_campaign(cid)["world_time"]
        return dict(q, name=t["name"], hp=t["hp"], to=after_hp(t, q), top=t["hp_max"], fire=t["mat"] in METAL, unmagic=t["magic"] and t["broken"],
                    clock=None if wt is None or not q.get("hours") else wt == q.get("wt"))          # другой мастер уже сдвинул часы — второй раз не предлагаем

    app.jinja_env.globals["break_asks"] = lambda cid, key: [facts(q, cid) for q in asks(cid, key)]

    def ruling_facts(rid):
        """Та же просьба для страницы «На решение»."""
        r = get_db().execute("SELECT * FROM rulings WHERE id = ?", (rid,)).fetchone()
        return facts(rulings.jload(r["after"], {}), r["campaign_id"])

    app.jinja_env.globals["break_ruling"] = ruling_facts

    def restore(t, hp):
        """Ремонт руками героев: сломанный магический предмет снова цел, но магии в нём больше нет. → (предмет, приписка Мастеру)."""
        lost = t["magic"] and t["broken"]
        return a.break_fix(t, hp, **({"magic": 0} if lost else {})), ", магии больше нет" if lost else ""

    def brace(cid, t, ch):
        """Плотник укрепил дверь или окно. → предмет после работы."""
        snap, was = a.Snapshot(), t["dc"]
        a.break_shot(snap, t)
        t = a.break_brace(t)
        record(cid, t, ch, f"{ch['name']}: {t['name']}, укрепление. Выбить теперь труднее", snap, "укрепление",
               f"{t['name']}: Сл выбить " + (f"была {was}, стала {t['dc']}" if was else "+5"))
        return t

    def work(cid, t, ch, spec, clock):
        """Сделать: починить и, если просили, сдвинуть часы мира. → предмет после работы."""
        if spec["job"] == "brace":
            return brace(cid, t, ch)
        snap, was = a.Snapshot(), t["hp"]
        a.break_shot(snap, t)
        t, lost = restore(t, after_hp(t, spec))
        wt = a.get_campaign(cid)["world_time"]
        if clock and spec.get("hours") and wt is not None:
            snap.wtime(cid)
            get_db().execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + spec["hours"] * 60, cid))
        record(cid, t, ch, f"{ch['name']}: {t['name']}, {spec['text']}. Сейчас: {t['word']}", snap, "ремонт",
               f"{t['name']}: ремонт, было {was}, стало {t['hp']} из {t['hp_max']}{lost}")
        if clock and spec.get("hours") and wt is not None:
            a.world_time_moved(cid, wt, wt + spec["hours"] * 60)          # свет догорает, сроки идут
        return t

    def not_now(t, spec):
        """Почему просьбу уже не выполнить: пока она ждала, предмет починили, сломали или укрепили без неё."""
        if spec["job"] == "brace":
            return "Укреплять уже нечего." if t["broken"] or t["brace"] or not t["door"] else ""
        return "" if hurt(t) else "Чинить уже нечего."

    def refuse(r):
        """Мастер отказал или игрок передумал: работа отдыха не потрачена."""
        g.pop("_break_asks", None)
        a.tool_rest_back(rulings.jload(r["after"], {}).get("rest"), r["character_id"])
        a.bump(r["campaign_id"])

    def allow(r):
        """Мастер разрешил просьбу (turntables/rulings.py) → что добавить к его ответу."""
        db, spec, cid = get_db(), rulings.jload(r["after"], {}), r["campaign_id"]
        db.execute("UPDATE rulings SET status = status WHERE id = ?", (r["id"],))          # два нажатия подряд: чинит только первое
        if db.execute("SELECT status FROM rulings WHERE id = ?", (r["id"],)).fetchone()[0] != "pending":
            abort(409)
        g.pop("_break_asks", None)
        t = a.break_load(spec.get("key"), cid)
        t = a.break_lock(t, cid) if t else None
        late = "Предмета уже нет." if t is None else not_now(t, spec)
        if late:
            return " " + late
        t = work(cid, t, a.get_character(r["character_id"]), spec, bool(request.form.get("clock")))
        return f" {t['name']}: {t['braced'] if spec['job'] == 'brace' else t['word']}."

    a.break_allow, a.break_refuse = allow, refuse

    def spec_of(t, ch, f):
        """Просьба из формы окна. → (что сделать, None) или (None, ошибка)."""
        want = f.get("job", "mend")
        job = next((j for j in jobs(t, ch) if j["id"] == want and want != "weak"), None)
        if job is None:
            return None, "Укреплять здесь уже нечего." if want == "brace" else "Чинить здесь уже нечего."
        if job["wait"]:
            return None, "Просьба уже у Мастера."
        if want == "brace":
            return {"job": "brace", "tool": job["tool"]["name"], "text": "укрепление, 1 минута", "mats": 1}, None
        tool = next((x for x in job["tools"] if x["eid"] == f.get("tool")), job["tool"])
        hours = f.get("hours", type=int)
        if hours not in HOURS:
            return None, "Выберите, сколько часов работать."
        spec, d1 = {"job": "mend", "tool": tool["name"], "hours": hours, "text": f"ремонт, {hours_text(hours)}", "mats": int(tool["eid"] == TINKER)}, (f.get("d1") or "").strip()
        if d1 and tool["eid"] == TINKER and job["fast"]:
            if not d1.isdigit() or not 1 <= int(d1) <= 20:
                return None, "Впишите, что выпало на к20 (от 1 до 20)."
            total = int(d1) + job["fast"]["bonus_n"]
            spec["fast"] = int(total >= ((deed(ch, tool["id"], "fast", True) or {}).get("dc") or BOOK_DC))
            spec["roll"] = f"к20: {d1} {job['fast']['bonus']} = {total}"
            spec["text"] += ", вдвое быстрее" if spec["fast"] else ""
        return spec, None

    @app.route("/campaign/<int:cid>/thing/<key>/job", methods=["POST"])
    @a.login_required
    def break_job(cid, key):
        """Ремонт и укрепление из окна «Инструмент»: Мастер делает сразу, игрок просит Мастера."""
        a.get_campaign(cid)
        t, ch, _ = aim(cid, key)
        t = a.break_lock(t, cid)
        spec, error = spec_of(t, ch, request.values) if t and ch else (None, "Инструментом здесь больше нечего делать.")
        if error:
            return {"ok": False, "error": error}, 400
        if a.is_admin():
            t = work(cid, t, ch, spec, bool(request.form.get("clock")))
            text = f"{t['name']}: " + (t["braced"] if spec["job"] == "brace" else f"{t['word']}, {t['hp']} из {t['hp_max']}")
        else:
            ask(cid, t, ch, spec)
            text = "Отправлено Мастеру" + ("" if not spec.get("roll") else ": вдвое быстрее" if spec["fast"] else ": обычным темпом")
        get_db().commit()
        return {"ok": True, "text": text}

    # ------------------------------------------------------------------ ремонт за короткий отдых: резчик по дереву и ткач
    def rest_things(ch, w):
        """Повреждённые вещи сцены, которые герой видит и может починить у костра."""
        return [t for t in a.break_scene(ch["campaign_id"]) if hurt(t) and t["mat"] == REST_MATS[w] and t["size"] in REST_SIZES and (t["seen"] or a.is_admin())]

    def rest_mend(ch, key, snap, rest_id, w):
        """Одна вещь — целиком; сломанную — только с разрешения Мастера. → (ошибка, что вышло, видят ли все)."""
        t = next((x for x in rest_things(ch, w) if x["key"] == key), None)
        t = a.break_lock(t, ch["campaign_id"]) if t else None
        if t is None or not hurt(t):
            return "Выберите, что чините.", "", False
        if t["broken"] and not a.is_admin():
            ask(ch["campaign_id"], t, ch, {"job": "whole", "tool": "Короткий отдых", "text": "ремонт за короткий отдых", "rest": rest_id})
            return "", f"{t['name']}: просьба у Мастера", False
        a.break_shot(snap, t)
        t, lost = restore(t, t["hp_max"])
        if lost:
            a.log_event(ch["campaign_id"], f"{t['name']}: ремонт{lost}", kind="check", gm_only=True)
        return "", f"{t['name']}: ремонт, снова {t['word']}", a.break_public(t)

    a.break_rest_things, a.break_rest_mend = rest_things, rest_mend

    def mine(cid):
        """Герои, которыми распоряжается смотрящий: у Мастера — весь отряд, у игрока — свои. Один раз за запрос."""
        if "_break_mine" not in g:
            g._break_mine = {}
        if cid not in g._break_mine:
            c, u = a.get_campaign(cid), a.current_user()
            who = [] if not u or a.is_spectator() or not a.is_admin() and not a.players_can_act(c) else a.load_characters(
                "c.campaign_id = ? AND c.owner_id IS NOT NULL AND c.status = 'alive'" + ("" if a.is_admin() else " AND c.owner_id = ?"),
                (cid,) if a.is_admin() else (cid, u["id"]))
            g._break_mine[cid] = [ch for ch in who if ch["calc"]["abilities"]]
        return g._break_mine[cid]

    def useful(t):
        """Есть ли смотрящему что делать у предмета инструментом — показывать ли кнопку «Инструмент»."""
        return any(jobs(t, ch, True) for ch in mine(t["cid"]))

    a.break_useful = useful

    def link(cid, key):
        t = a.break_load(key, cid)
        return url_for("break_tools", cid=cid, key=key) if t and useful(t) else ""

    app.jinja_env.globals["break_tools_link"] = link

    def aim(cid, key):
        """Предмет и герой запроса; чужого, скрытого и не своего здесь нет. → (предмет, герой, все, кому есть что делать)."""
        t = a.break_load(key, cid)
        if t is None:
            abort(404)
        heroes = [ch for ch in mine(cid) if jobs(t, ch, True)]
        want = request.values.get("who", type=int)
        if want and want not in [ch["id"] for ch in mine(cid)]:
            abort(403)
        return t, next((ch for ch in heroes if ch["id"] == want), None if want else heroes[0] if heroes else None), heroes

    @app.route("/campaign/<int:cid>/thing/<key>/tools")
    @a.login_required
    def break_tools(cid, key):
        """Окно «Инструмент»: предмет и дела героя."""
        a.get_campaign(cid)
        t, ch, heroes = aim(cid, key)
        if ch is None:
            return {"ok": False, "error": "Инструментом здесь больше нечего делать."}, 409
        todo, wt = jobs(t, ch), a.get_campaign(cid)["world_time"]
        checks = {j["row"]["key"]: dict(j["row"], dc_sure=1) for j in todo if j.get("row")}
        return render_template("_break_tools.html", t=t, ch=ch, heroes=heroes, jobs=todo, cid=cid, key=key, clock=a.is_admin() and wt is not None, hours_text=hours_text,
                               chk={"name": ch["name"], "url": url_for("break_weak", cid=cid, key=key, who=ch["id"]), "can_log": True, "checks": checks})

    def record(cid, t, ch, text, snap, did, gm=""):
        """В журнал: всем, если предмет видят все, иначе — хозяину героя и Мастеру. Преграда поля — ещё и шаг истории поля."""
        to = {} if a.break_public(t) else {"private_to": ch["owner_id"]}
        log_id = a.log_event(cid, text, kind="check", undo=snap.dump(), **to)
        if gm:          # числа — только Мастеру
            a.log_event(cid, gm, kind="check", gm_only=True)
        if t["kind"] == "wl":
            g.break_done = [dict(t, did=did)]
            a.break_after(cid, log_id)
        a.bump(cid)

    @app.route("/campaign/<int:cid>/thing/<key>/weak", methods=["POST"])
    @a.login_required
    def break_weak(cid, key):
        """Поиск слабого места: бросок из окна проверки, у стеклодува — без броска."""
        a.get_campaign(cid)
        t, ch, _ = aim(cid, key)
        t = a.break_lock(t, cid)          # двое ищут разом — попытка всё равно одна
        job = next((j for j in jobs(t, ch) if j["id"] == "weak"), None) if t and ch else None
        if job is None:
            return {"ok": False, "error": "Слабое место здесь уже искали."}, 409
        found, line, row = True, f"{ch['name']}: {job['tool']['name']}", job.get("row")
        if row:
            error, line, total = a.check_rolled(ch, row)
            if error:
                return {"ok": False, "error": error}, 400
            found = total >= ((deed(ch, job["tool"]["id"], "weak", True) or {}).get("dc") or BOOK_DC)
        snap = a.Snapshot()
        a.break_shot(snap, t)
        a.break_put(t, **({"weak": 1} if found else {"weakno": ch["name"]}))
        say = "слабое место найдено, урон атаки ×2" if found else "слабое место не нашлось"
        record(cid, t, ch, f"{line}. {t['name']}: {say}", snap, say.partition(",")[0])
        get_db().commit()
        return {"ok": True, "text": f"{t['name']}: {say}", "say": say[:1].upper() + say[1:]}
