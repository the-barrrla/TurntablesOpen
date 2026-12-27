"""«Сцены за столом»: что Мастер показывает на весь экран телевизора посреди игры.

Семь сцен: появление врага, прибытие, отсчёт, часы беды, голос из темноты, небо павших, титры сессии. Страница Мастера —
/campaign/<id>/stage (templates/stage.html, static/stage.js), показ — static/tv-stage.js, рисунки — static/scenes-foe.js и
foes-art*.js, scenes-arrive.js, scenes-table.js. Кому из чудовищ какой силуэт — turntables/foe_looks.py.

На экране всегда одна сцена: новая сменяет прежнюю. Лежит в tv_stage (строка на кампанию), телевизор забирает её опросом
/tv/state → stage. Короткая сцена уходит сама, «держать» оставляет её, пока Мастер не уберёт. Отсчёт считает сервер.
Игрокам на телефоны ничего не уходит: это общий экран стола.
"""
import json
import re
import time

from turntables import bestiary, foe_looks, session_zero

KINDS = [("foe", "Появление врага", "u-skull"), ("arrive", "Прибытие", "u-compass"), ("timer", "Отсчёт", "u-hourglass"), ("doom", "Часы беды", "u-eye"),
         ("voice", "Голос из темноты", "u-message"), ("fallen", "Небо павших", "u-heart"), ("credits", "Титры сессии", "u-scroll")]
NAMES = {k: n for k, n, _ in KINDS}
PLACES = [("arr-city", "Город"), ("arr-village", "Деревня"), ("arr-inn", "Таверна"), ("arr-port", "Порт"), ("castle", "Замок"), ("arr-woods", "Лес"), ("arr-swamp", "Болото"),
          ("arr-snow", "Снега"), ("drake", "Горы"), ("caravan", "Пустыня"), ("arr-ruins", "Руины"), ("arr-dungeon", "Подземелье"), ("arr-hall", "Город под горой"),
          ("deep", "Под водой"), ("isles", "Небесные острова"), ("gate", "Другой мир"), ("arr-hell", "Преисподняя")]
# слово в названии места → вид; порядок важен: «Лесная крепость» — крепость
GUESS = [("таверн|трактир|постоял|корчм|харчев", "arr-inn"), ("порт|гаван|причал|пристан|верф|бухт|маяк", "arr-port"), ("подзем|катаком|склеп|гробниц|усыпальн|пещер|шахт|темниц|логов|подвал", "arr-dungeon"),
         ("руин|развалин|забыт|древн|храм|святилищ", "arr-ruins"), ("замок|замк|крепост|цитадел|форт|башн|дворец", "castle"), ("болот|топ[ьи]|трясин|тоф", "arr-swamp"), ("снег|снеж|лёд|лед[ня]|льд|мороз|север|зим|стуж", "arr-snow"),
         ("пустын|песк|песч|дюн|оазис|каньон", "caravan"), ("дварф|дворф|подгорн|чертог|кузн", "arr-hall"), ("гор[аыуе]?\\b|горн|перевал|пик|хреб|утёс|скал", "drake"), ("лес|рощ|чащ|дубрав|бор\\b", "arr-woods"),
         ("ад\\b|аверн|преисподн|бездн|пекл", "arr-hell"), ("остров|облак|небес", "isles"), ("дн[оа]\\b|глубин|подводн|затон", "deep"), ("врат|портал|план\\b|астрал|фейвайлд|сумрач", "gate"),
         ("город|столиц|полис|рынок|квартал", "arr-city"), ("деревн|село|хутор|посёл|посел|ферм|мельниц", "arr-village")]
TIMERS = [("tm-candle", "Свеча", "Свеча догорела"), ("tm-glass", "Песочные часы", "Песок кончился"), ("tm-fuse", "Фитиль", "Взрыв!"), ("tm-flood", "Вода прибывает", "Вода дошла доверху"), ("tm-dawn", "До рассвета", "Рассвело")]
MINUTES = (1, 2, 3, 5, 10, 15)
TONES = [("ghost", "Призрак"), ("hell", "Исчадие"), ("holy", "Божество"), ("wild", "Дух природы"), ("deep", "Бездна")]
SIZES = (4, 6, 8, 12)
HOLD = {"foe": 17, "arrive": 16, "voice": 9, "doom": 14, "fallen": 60, "credits": 40}      # сколько сцена висит сама, с
OVER = 14                    # сколько видна развязка отсчёта, с

SCHEMA = """
CREATE TABLE IF NOT EXISTS tv_stage (             -- что идёт на телевизоре: одна сцена на кампанию (turntables/stage.py)
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    n           INTEGER NOT NULL DEFAULT 0,       -- номер показа: по нему телевизор понимает, что сцена новая
    kind        TEXT NOT NULL DEFAULT '',         -- пусто — ничего
    data        TEXT NOT NULL DEFAULT '{}',
    started     REAL NOT NULL DEFAULT 0,
    hold        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS doom_clocks (          -- часы беды: Мастер прибавляет деления, полный круг — беда случилась
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    what        TEXT NOT NULL DEFAULT '',         -- что случится, когда круг замкнётся
    size        INTEGER NOT NULL DEFAULT 8,
    filled      INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS stage_looks (          -- облик, который Мастер выбрал существу рукой (для всех кампаний)
    ref  TEXT PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fallen_names (         -- «Небо павших»: кого вписал Мастер, кроме погибших героев кампании
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    note        TEXT NOT NULL DEFAULT ''
);
"""


def upgrade(db):
    db.executescript(SCHEMA)


def clean(text, limit):
    return " ".join(str(text or "").split())[:limit].strip()


def guess_place(label):
    low = str(label or "").lower()
    return next((place for rx, place in GUESS if re.search(rx, low)), "arr-village")


def bare(name):
    """«Гоблин 2» → «Гоблин»: на экран выходит один, без номера."""
    return re.sub(r"\s+\d+$", "", clean(str(name or "").replace("★", ""), 100))


HER, ITS = ("нежить", "аберрация", "фея", "слизь"), ("чудовище", "исчадие", "растение")


def titled(m):
    """Строка под именем: «Огромный дракон», «Средняя нежить», «Громадное чудовище». Мировоззрение и подвид игрокам не выдаём."""
    if not m:
        return ""
    kind, size = clean(re.sub(r"[(,].*", "", m.get("type") or ""), 75), m.get("size") or ""
    word = kind.lower().split(" ")[0]
    if word in HER or word in ITS:
        size = re.sub(r"(ый|ий|ой)$", lambda e: ("яя" if size.endswith("ний") else "ая") if word in HER else ("ее" if size.endswith("ний") else "ое"), size)
    return clean(f"{size} {kind}", 100).capitalize()


def install(a):
    app, get_db = a.app, a.get_db

    def row_of(cid):
        r = get_db().execute("SELECT * FROM tv_stage WHERE campaign_id = ?", (cid,)).fetchone()
        return dict(r, data=json.loads(r["data"] or "{}")) if r else {"n": 0, "kind": "", "data": {}, "started": 0, "hold": 0}

    def timer_left(d, started, now):
        """Сколько секунд осталось: паузу и «±30 с» помнит сама запись."""
        return d["left"] if d.get("paused") else d["left"] - (now - started)

    def live(cid):
        """Сцена, которая идёт сейчас, — или None. age — сколько секунд она уже на экране: телевизор, открытый посреди
        сцены, подхватывает её с этого места."""
        r = row_of(cid)
        if not r["kind"]:
            return None
        now, d = time.time(), r["data"]
        out = {"key": f"{cid}-{r['n']}", "kind": r["kind"], "name": NAMES[r["kind"]], "data": d, "age": round(now - r["started"], 2), "hold": bool(r["hold"])}
        if r["kind"] == "timer":
            left = timer_left(d, r["started"], now)
            if left < -OVER and not r["hold"]:
                return None
            out.update(left=round(left, 2), total=d["total"], paused=bool(d.get("paused")), age=round(now - d.get("born", r["started"]), 2))
        elif not r["hold"] and out["age"] > d.get("secs", HOLD[r["kind"]]):
            return None
        else:
            out["secs"] = None if r["hold"] else d.get("secs", HOLD[r["kind"]])
        return out

    def put(cid, kind, data, hold=False):
        now = time.time()
        if kind == "timer":
            data["born"] = now
        get_db().execute("INSERT INTO tv_stage (campaign_id, n, kind, data, started, hold) VALUES (?, 1, ?, ?, ?, ?) ON CONFLICT(campaign_id) DO UPDATE SET"
                         " n = n + 1, kind = excluded.kind, data = excluded.data, started = excluded.started, hold = excluded.hold",
                         (cid, kind, json.dumps(data, ensure_ascii=False), now, int(hold)))

    def save(cid, data, started=None):
        get_db().execute("UPDATE tv_stage SET data = ?, started = COALESCE(?, started) WHERE campaign_id = ?", (json.dumps(data, ensure_ascii=False), started, cid))

    def drop(cid):
        get_db().execute("UPDATE tv_stage SET kind = '', data = '{}', n = n + 1 WHERE campaign_id = ?", (cid,))

    # ---------------- появление врага ----------------
    def find(who):
        """Существо по ссылке «srd:goblin» или по имени из поля."""
        who = clean(str(who or "").replace("★", ""), 150)
        if not who:
            return None
        m = bestiary.get(who, get_db())
        if m:
            return m
        want = bestiary.fold(who)
        customs, srd = bestiary.all_monsters(get_db())
        return next((m for m in customs + srd if want in (bestiary.fold(m["name"]), bestiary.fold(m.get("en") or "~"))), None)

    def look_for(m):
        """Облик существа: выбранный Мастером или из таблицы. own — выбран рукой."""
        base = foe_looks.look_of(m or {"name": "", "type_key": "humanoid"})
        r = get_db().execute("SELECT data FROM stage_looks WHERE ref = ?", (bestiary.ref_of(m),)).fetchone() if m else None
        return dict(base, **json.loads(r["data"]), own=True) if r else dict(base, own=False)

    def foe_card(m, name=""):
        """Всё для полей «Появления»: имя, титул, облик, свет, глаза, место."""
        look = look_for(m)
        return {"ref": bestiary.ref_of(m) if m else "", "who": m["name"] if m else "", "name": name or (bare(m["name"]) if m else ""), "title": titled(m), "look": look}

    def fight_foes(cid):
        """Враги идущего боя, каждый вид один раз: под тем именем, под которым их видят игроки."""
        out, seen = [], set()
        for r in get_db().execute("SELECT t.name, t.monster FROM combatants t JOIN combats b ON b.id = t.combat_id WHERE b.campaign_id = ? AND t.kind = 'enemy' ORDER BY t.id", (cid,)):
            name = bare(r["name"])
            if name and (name, r["monster"]) not in seen:
                seen.add((name, r["monster"]))
                out.append({"name": name, "ref": r["monster"] or ""})
        return out

    def foe_data(cid, f):
        m = find(f.get("ref") or f.get("who"))
        name = clean(f.get("name"), 100) or (bare(m["name"]) if m else "")
        if not name:
            return None, "Выберите существо или впишите имя."
        base = look_for(m)
        auto = foe_looks.look_of(m) if m else None
        look = foe_looks.chosen(f.get("look"), base) if f.get("look") else dict(auto or base)
        if look is None:
            return None, "Такого облика нет."
        for key, allowed in (("place", foe_looks.PLACES), ("hue", foe_looks.HUES), ("eye", foe_looks.EYES)):
            look[key] = f.get(key) if f.get(key) in dict(allowed) else look.get(key) or base.get(key)
        look = {k: look[k] for k in ("look", "hue", "eye", "place", "opt")}
        if m:          # выбор запоминается за существом; вернул как было — забываем
            ref = bestiary.ref_of(m)
            if look == {k: auto[k] for k in look}:
                get_db().execute("DELETE FROM stage_looks WHERE ref = ?", (ref,))
            else:
                get_db().execute("INSERT INTO stage_looks (ref, data) VALUES (?, ?) ON CONFLICT(ref) DO UPDATE SET data = excluded.data",
                                 (ref, json.dumps(dict(look, pick=f.get("look") or ""), ensure_ascii=False)))
        return dict(look, name=name, title=clean(f.get("title"), 90), kin=(m or {}).get("type_key") or "humanoid"), None

    # ---------------- прибытие ----------------
    def heroes_n(cid):
        return max(1, min(8, len([1 for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]) or 4))

    def arrive_start(cid):
        """Последняя точка пути на опубликованной карте и сегодняшний день мира."""
        r = get_db().execute("SELECT p.label FROM map_path p JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ? AND m.published = 1 AND p.label != ''"
                             " ORDER BY p.id DESC LIMIT 1", (cid,)).fetchone()
        clock = a.world_clock(a.get_campaign(cid))
        name = clean(r["label"], 100) if r else ""
        return {"name": name, "sub": clock["date"] if clock else "", "view": guess_place(name) if name else "arr-city"}

    # ---------------- часы беды ----------------
    def clocks(cid):
        return [dict(r) for r in get_db().execute("SELECT * FROM doom_clocks WHERE campaign_id = ? ORDER BY id", (cid,))]

    def doom_show(cid, r, was):
        put(cid, "doom", {"id": r["id"], "title": r["title"], "what": r["what"], "size": r["size"], "filled": r["filled"], "was": was})

    # ---------------- небо павших ----------------
    def fallen(cid):
        """Погибшие герои кампании и те, кого вписал Мастер. Тайных героев список не выдаёт: load_characters для Мастера
        знает всех, поэтому берём только тех, кого видит стол."""
        hidden = {h["id"] for h in app.jinja_env.globals["hero_hidden"](cid)}
        out = [{"name": ch["name"], "note": ", ".join(x for x in (ch["race_name"], ch["class_name"]) if x), "hero": True}
               for ch in a.load_characters("c.campaign_id = ? AND c.status = 'dead'", (cid,)) if ch["id"] not in hidden]
        return out + [dict(r, hero=False) for r in get_db().execute("SELECT id, name, note FROM fallen_names WHERE campaign_id = ? ORDER BY id", (cid,))]

    # ---------------- титры ----------------
    def session_list(cid):
        return [dict(r) for r in get_db().execute("SELECT number, title, status FROM sessions WHERE campaign_id = ? AND status != 'planned' ORDER BY number DESC, id DESC", (cid,))]

    def credits(cid, number):
        """Строки титров одной сессии: [{h: заголовок, rows: [[слева, справа]]}]. Только то, что уже видели игроки."""
        db, c = get_db(), a.get_campaign(cid)
        ses = db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND number = ? AND status != 'planned' ORDER BY id DESC LIMIT 1", (cid, number)).fetchone()
        if ses is None:
            return None
        hidden = {h["id"] for h in app.jinja_env.globals["hero_hidden"](cid)}
        heroes = [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] != "left" and ch["id"] not in hidden]
        blocks = [{"h": "Герои", "rows": [[ch["name"] + (" †" if ch["status"] == "dead" else ""), ch["owner"] or ""] for ch in heroes]}]
        st = a.stats_session(cid, number)
        if st["titles"]:
            blocks.append({"h": "Отличились", "rows": [[t["name"], t["who"], t["text"]] for t in st["titles"][:9]]})
        foes = {}
        for r in db.execute("SELECT parts FROM combat_reports WHERE campaign_id = ? AND session_number = ? ORDER BY id", (cid, number)):
            for p in json.loads(r["parts"] or "[]"):
                if p.get("side") == "enemy" and not p.get("veiled") and bare(p["name"]):          # кто так и остался спрятан на поле — не в титрах
                    foes[bare(p["name"])] = foes.get(bare(p["name"]), 0) + 1
        if foes:
            blocks.append({"h": "Враги", "rows": [[name + (f" × {n}" if n > 1 else ""), ""] for name, n in list(foes.items())[:16]]})
        blocks += a.faction_credits(cid, number)               # «Стража: Доверие → Дружба» (turntables/faction_session.py)
        if st["found"]:
            blocks.append({"h": "Находки", "rows": [[x, ""] for x in st["found"][:14]]})
        if st["facts"]:
            blocks.append({"h": "Сессия", "rows": [[k, v] for k, v in st["facts"]]})
        blocks = [b for b in blocks if b["rows"]]
        lines = sum(len(b["rows"]) + 2 for b in blocks)
        nxt = db.execute("SELECT date FROM sessions WHERE campaign_id = ? AND status = 'planned' AND date != '' ORDER BY number LIMIT 1", (cid,)).fetchone()
        return {"camp": a.campaign_title(c), "ses": session_zero.session_name(ses["number"]), "title": ses["title"] or "", "blocks": blocks,
                "end": "Продолжение следует", "next": clean(nxt["date"], 40) if nxt else "", "n": max(1, min(8, len(heroes))), "roll": round(16 + lines * 1.7, 1), "secs": round(16 + lines * 1.7 + 9, 1)}

    # ---------------- показ ----------------
    def build(cid, kind, f):
        """Данные сцены из полей страницы: (данные, ошибка). Тем же ответом живёт предпросмотр на странице Мастера."""
        if kind == "foe":
            return foe_data(cid, f)
        if kind == "arrive":
            name = clean(f.get("name"), 100)
            view = f.get("view") if f.get("view") in dict(PLACES) else guess_place(name)
            return ({"name": name, "sub": clean(f.get("sub"), 90), "view": view, "n": heroes_n(cid)}, None) if name else (None, "Впишите название места.")
        if kind == "timer":
            view = f.get("view") if f.get("view") in {t[0] for t in TIMERS} else TIMERS[0][0]
            try:
                secs = round(float(str(f.get("minutes") or "").replace(",", ".")) * 60)
            except ValueError:
                secs = 0
            if not 5 <= secs <= 60 * 60:
                return None, "Сколько дать времени: от 5 секунд до часа."
            return {"view": view, "title": clean(f.get("title"), 120), "over": clean(f.get("over"), 60) or next(t[2] for t in TIMERS if t[0] == view), "total": secs, "left": secs}, None
        if kind == "voice":
            text = "\n".join(filter(None, (clean(x, 300) for x in str(f.get("text") or "").splitlines())))[:300]
            tone = f.get("tone") if f.get("tone") in dict(TONES) else TONES[0][0]
            return ({"text": text, "who": clean(f.get("who"), 60), "tone": tone, "secs": round(HOLD["voice"] + len(text) / 11, 1)}, None) if text else (None, "Впишите, что сказал голос.")
        if kind == "fallen":
            rows = [{"name": x["name"], "note": x["note"]} for x in fallen(cid)][-8:]
            return ({"heroes": rows, "secs": max(HOLD["fallen"], 20 + 6 * len(rows))}, None) if rows else (None, "Павших пока нет. Погибшие герои попадают сюда сами, остальных впишите.")
        if kind == "credits":
            data = credits(cid, f.get("session", type=int) if hasattr(f, "getlist") else f.get("session"))
            return (data, None) if data else (None, "Выберите сессию, которая уже началась.")
        return None, "Неизвестная сцена."

    def act(cid, f):
        """Команда со страницы или с пульта → текст ошибки или None."""
        db, action, r = get_db(), f.get("action", ""), row_of(cid)
        if action == "show":
            kind = f.get("kind", "")
            data, error = build(cid, kind, f)
            if error:
                return error
            put(cid, kind, data, f.get("hold") == "1")
            return wake(cid)
        if action == "off":
            drop(cid)
            return None
        if action == "hold":
            db.execute("UPDATE tv_stage SET hold = ? WHERE campaign_id = ?", (int(f.get("on") == "1"), cid))
            return None
        if action in ("plus", "minus", "pause", "resume"):
            if r["kind"] != "timer":
                return "Отсчёт уже закончился."
            now, d = time.time(), r["data"]
            left = timer_left(d, r["started"], now)
            if action in ("plus", "minus"):
                left = max(1, max(0, left) + (30 if action == "plus" else -30))
                d["total"] = max(d["total"], left)
            elif left <= 0:
                return "Время уже вышло."
            d["left"] = left
            d["paused"] = action == "pause" if action in ("pause", "resume") else bool(d.get("paused"))
            save(cid, d, now)
            return None
        if action == "clock_new":
            title = clean(f.get("title"), 80)
            if not title:
                return "Как называется беда?"
            size = f.get("size", type=int)
            db.execute("INSERT INTO doom_clocks (campaign_id, title, what, size) VALUES (?, ?, ?, ?)", (cid, title, clean(f.get("what"), 120), size if size in SIZES else 8))
            return None
        if action.startswith("clock_"):
            k = db.execute("SELECT * FROM doom_clocks WHERE id = ? AND campaign_id = ?", (f.get("id", type=int), cid)).fetchone()
            if k is None:
                return "Этих часов уже нет."
            k, was = dict(k), k["filled"]
            if action == "clock_del":
                db.execute("DELETE FROM doom_clocks WHERE id = ?", (k["id"],))
                return None
            if action in ("clock_plus", "clock_minus", "clock_tick"):
                k["filled"] = max(0, min(k["size"], was + (-1 if action == "clock_minus" else 1)))
                db.execute("UPDATE doom_clocks SET filled = ? WHERE id = ?", (k["filled"], k["id"]))
            if action in ("clock_tick", "clock_show"):
                doom_show(cid, k, was)
                return wake(cid)
            return None
        if action == "fallen_add":
            name = clean(f.get("name"), 75)
            if not name:
                return "Впишите имя."
            db.execute("INSERT INTO fallen_names (campaign_id, name, note) VALUES (?, ?, ?)", (cid, name, clean(f.get("note"), 90)))
            return None
        if action == "fallen_del":
            db.execute("DELETE FROM fallen_names WHERE id = ? AND campaign_id = ?", (f.get("id", type=int), cid))
            return None
        return "Неизвестная команда."

    def wake(cid):
        """Сцену показали — телевизор должен быть на этой кампании."""
        scr = a.tv_screen()
        if scr["campaign_id"] == cid:
            return None
        if not any(c["id"] == cid for c in a.tv_campaigns()):
            return "Учебная кампания на телевизор не выводится."
        a.tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)
        return None

    @app.route("/campaign/<int:cid>/stage", methods=["GET", "POST"])
    @a.admin_required
    def stage(cid):
        c, req = a.get_campaign(cid), a.request
        if req.method == "POST":
            error = act(cid, req.form)
            get_db().rollback() if error else get_db().commit()
            if req.headers.get("X-Requested-With") == "fetch":
                return {"ok": not error, "error": error, "stage": live(cid)}, 400 if error else 200
            if error:
                a.flash(error, "error")
            return a.redirect(a.safe_next(req.form.get("next")) if req.form.get("next") else a.url_for("stage", cid=cid, scene=req.form.get("scene") or None))
        now = live(cid)
        scene = req.args.get("scene") if req.args.get("scene") in NAMES else now["kind"] if now and now["kind"] in dict((k, 1) for k, _, _ in KINDS) else "foe"
        ctx = {"foe": None}
        if scene == "foe":
            foes = fight_foes(cid)
            who, name = req.args.get("who"), clean(req.args.get("name"), 100)
            if not who and not name and foes:
                who, name = foes[0]["ref"], foes[0]["name"]
            ctx = {"foe": foe_card(find(who), name), "foes": foes, "looks": foe_looks.LOOKS, "places": foe_looks.PLACES, "hues": foe_looks.HUES, "eyes": foe_looks.EYES}
        elif scene == "arrive":
            ctx["arrive"], ctx["views"] = arrive_start(cid), PLACES
        elif scene == "timer":
            ctx["timers"], ctx["minutes"] = TIMERS, MINUTES
        elif scene == "doom":
            ctx["clocks"], ctx["sizes"] = clocks(cid), SIZES
        elif scene == "voice":
            ctx["tones"] = TONES
        elif scene == "fallen":
            ctx["fallen"] = fallen(cid)
        elif scene == "credits":
            ctx["sessions"] = session_list(cid)
        return a.render_template("stage.html", c=c, kinds=KINDS, scene=scene, now=now, scene_name=NAMES[scene], heroes_n=heroes_n(cid), **ctx)

    @app.route("/campaign/<int:cid>/stage/preview", methods=["POST"])
    @a.admin_required
    def stage_preview(cid):
        """Та же сцена для окошка на странице Мастера: ничего не показывает и не запоминает."""
        a.get_campaign(cid)
        f, kind = a.request.form, a.request.form.get("kind", "")
        if kind == "doom":
            k = get_db().execute("SELECT * FROM doom_clocks WHERE id = ? AND campaign_id = ?", (f.get("id", type=int), cid)).fetchone()
            data, error = ({"title": k["title"], "what": k["what"], "size": k["size"], "filled": k["filled"], "was": max(0, k["filled"] - 1)}, None) if k else (None, "Этих часов уже нет.")
        else:
            data, error = build(cid, kind, f)
        get_db().rollback()
        return {"ok": not error, "error": error, "data": data}

    @app.route("/campaign/<int:cid>/stage/foe")
    @a.admin_required
    def stage_foe(cid):
        """Поля «Появления» для выбранного существа."""
        a.get_campaign(cid)
        m = find(a.request.args.get("who"))
        return {"ok": bool(m), "foe": foe_card(m, clean(a.request.args.get("name"), 100)) if m else None}

    @app.route("/campaign/<int:cid>/stage/now")
    @a.admin_required
    def stage_now(cid):
        a.get_campaign(cid)
        return {"stage": live(cid)}

    a.stage_live, a.stage_put, a.stage_drop = live, put, drop
    a.stage_look, a.stage_wake = look_for, wake          # облик существа и «телевизор на эту кампанию» — для «Фаз босса» (turntables/boss_phases.py)
    app.jinja_env.globals.update(stage_kinds=KINDS, stage_live=live)
