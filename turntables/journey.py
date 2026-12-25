"""Дорога по дням на карте мира: маршрут из точек, дни пути и «До ближайшего события».

Мастер ставит точки на карте (режим «Маршрут»), у каждого отрезка выбирает местность, говорит, как идут и кто ищет дорогу, и
выходит в путь. Дальше — день за днём: поиск дороги, спасброски за лишние часы, встреча, привал. Кости бросают люди: встречу
Мастер вписывает числом, проверки приходят героям окном «Мастер просит бросок». Отряд сбился — это видит только Мастер: ни
страница игрока, ни телевизор, ни лог об этом не говорят, фишка у игроков идёт как ни в чём не бывало (journey_rules.seen_after).

Где лежит: таблица journeys, один маршрут на карту (plan — собирается, road — в пути, done и stopped — кончились). data:
  legs — [{"x", "y", "label", "t"}] точки и местность отрезка до них (на нарисованной карте ещё via — точки дороги, по которой
  идут, mix — доли местностей, own — местность выбрал Мастер); go, speed, hours, gallop — чем, сколько и как идут;
  scout — кто ищет дорогу («pc:1»), aids — карта или солнце (преимущество); climate («map» — по карте), season, seed, sky — погода;
  clims — климат каждого прошедшего дня: {день: климат};
  jobs — {"pc:1": {"job", "row"}} дела и место в строю;
  в пути: day, at — где отряд, seen — где он по мнению игроков, leg — номер отрезка, from — начало отрезка, walked — мили,
  t0 — утро этого дня по часам мира, meets — броски на встречи вперёд, nav_leg — отрезок, где дорогу уже нашли;
  today — {"meet", "dist", "nav", "nav_rid", "lost", "march", "slow", "eff", "clock", "out", "why", "rest0", "field"}.

Подключение: install(app_module) в app.py, после travel и rest_night.
"""
import json

from flask import abort, g, request, url_for

from turntables import food_rules as F
from turntables import gen_weather as GW
from turntables import journey_rules as R
from turntables import travel as T
from turntables import vtt_weather as VW
from turntables import world_calendar as wcal

SCHEMA = """
CREATE TABLE IF NOT EXISTS journeys (          -- маршрут отряда на карте мира (turntables/journey.py)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    map_id      INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'plan',
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS journeys_map ON journeys(map_id, status);
"""
DAY, NIGHT = wcal.DAY, 8 * 60
MORNING = 8 * 60                      # во сколько выходят, если «утром»
RUN_DAYS = 60                         # сколько дней подряд проходит «До ближайшего события» самое большее
WALK_CAP = 16                         # судно плывёт и ночью: часы мира за день пути — не больше 16, остальное — сон на борту


class Wrong(Exception):
    """Понятная Мастеру причина, почему действие не сделано."""


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("journeys", "map_path")      # отмена дня пути (restore_snapshot)

    # ------------------------------------------------------------------ хранение
    def data_of(row):
        try:
            d = json.loads(row["data"] or "{}")
        except ValueError:
            d = {}
        d = d if isinstance(d, dict) else {}
        d.setdefault("legs", [])
        d.setdefault("jobs", {})
        d.setdefault("today", {})
        d["food_on"] = a.campaign_rules(row["campaign_id"])["food"]["mode"] != "off"          # дело «Ищет еду»
        return d

    def on_map(mid):
        return get_db().execute("SELECT * FROM journeys WHERE map_id = ? AND status IN ('plan', 'road') ORDER BY id DESC LIMIT 1", (mid,)).fetchone()

    def on_road(cid):
        """Отряд в пути: маршрут кампании, который сейчас идёт, или None."""
        return get_db().execute("SELECT * FROM journeys WHERE campaign_id = ? AND status = 'road' ORDER BY id DESC LIMIT 1", (cid,)).fetchone()

    def put(row, d, status=None):
        get_db().execute("UPDATE journeys SET data = ?, status = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), status or row["status"], row["id"]))

    def geo(m):
        mpp = a.travel_scale(m)
        return (m["w"], m["h"], mpp) if mpp else None

    def last_point(mid):
        return get_db().execute("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,)).fetchone()

    def world_time(cid):
        return get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def rules(cid):
        r = a.campaign_rules(cid)
        return r["road"], r["nums"]

    # ------------------------------------------------------------------ кто идёт
    def members(cid):
        """Живые герои и НПС отряда: [{"key", "name", "pp", "owner", "id"}]. pp — пассивное Восприятие (у НПС может не быть).
        У НПС ещё pub — имя для игроков, которые его не ведут: «???», пока Мастер имя не открыл; None — НПС игрокам не показан."""
        out = [{"key": f"pc:{ch['id']}", "id": ch["id"], "name": ch["name"], "pp": ch["calc"]["passive"], "owner": ch["owner_id"], "ch": ch}
               for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["status"] == "alive"]
        npc_pp = app.jinja_env.globals["npc_pp"]
        for r in get_db().execute("SELECT * FROM npcs WHERE campaign_id = ? AND companion = 1 ORDER BY name COLLATE NOCASE", (cid,)):
            if not a.pal_dead(r["id"]):
                out.append({"key": f"npc:{r['id']}", "id": r["id"], "name": r["name"], "pp": npc_pp(json.loads(r["data"] or "{}"))[0], "owner": a.pal_lead(r), "ch": None,
                            "pub": a.npc_display(r) if r["listed"] else None})
        return out

    def job_of(d, key):
        j = d["jobs"].get(key) or {}
        job = "nav" if d.get("scout") == key else j.get("job") if j.get("job") in R.JOB and j.get("job") != "nav" and (j["job"] != "food" or d.get("food_on")) else "watch"
        return {"job": job, "row": j.get("row") if j.get("row") in R.ROW else "mid"}

    # ------------------------------------------------------------------ погода
    def clime(m, d, at):
        """Климат в точке карты: по карте или тот, что выбрал Мастер."""
        w = a.world_of(m["id"]) if d["climate"] == "map" else None
        return w.climate_at(*at) if w else d["climate"] if d["climate"] in GW.CLIMATE_NAMES else "temperate"

    def climes(m, d, start, gm_):
        """Какой климат ждёт отряд по пути — по порядку, без мелких вкраплений."""
        got, p = [], start
        for leg in d["legs"]:
            line = R.way(p, leg, gm_)
            far = R.length(line, gm_)
            got += [clime(m, d, R.cut(line, far * q / 24, gm_)[-1]) for q in range(24)]
            p = (leg["x"], leg["y"])
        got.append(clime(m, d, p))
        out = []
        for k, c in enumerate(got):                       # где отряд стоит и куда придёт — всегда, в середине — от двух замеров подряд
            if (k in (0, len(got) - 1) or c == got[k + 1]) and (not out or out[-1] != c):
                out.append(c)
        return [GW.CLIMATE_NAMES[k].lower() for k in out]

    def sky(d, n, nums):
        """Погода n-го дня пути: прогноз генератора или то, что поставил Мастер."""
        climate = (d.get("clims") or {}).get(str(n)) or (d["climate"] if d["climate"] in GW.CLIMATE_NAMES else "temperate")
        days = GW.forecast(climate, d["season"], max(1, min(R.MAX_DAYS, n)), {}, {}, d["seed"], nums)
        w, own = dict(days[-1]), (d.get("sky") or {}).get(str(n))
        if own in GW.SKY and own != w["kind"]:
            wind = "strong" if own == "storm" else "light" if w["kind"] == "storm" else w["wind"]
            field = GW.field_weather(own, w["t"], climate, wind)
            keep = [x for x in w["rules"] if "холод:" in x or "жара:" in x]
            w.update(kind=own, wind=wind, field=field, sky_text=GW.sky_text(own, w["t"], climate), wind_text=GW.WIND_NAMES[wind],
                     rules=VW.rules_of(field) + ([GW.SNOW] if own in ("heavy", "storm") and w["t"] <= 0 else []) + keep)
        icon = "u-frozen" if w["field"] and w["field"]["k"] in ("snow", "blizzard") else R.SKY_ICON[w["kind"]]
        return {"kind": w["kind"], "icon": icon, "field": w["field"], "rules": w["rules"], "short": R.sky_short(w, GW.SNOW in w["rules"]), "text": f"{R.sky_word(w)}, {w['t_text']}", "word": R.sky_word(w), "t": w["t"]}

    def road_sky(cid):
        """Погода сегодняшнего дня пути — для телевизора (turntables/sky.py); None — отряд не в пути или погода выключена."""
        road, nums = rules(cid)
        row = on_road(cid) if road["weather"] else None
        if row is None:
            return None
        w = sky(data_of(row), data_of(row)["day"], nums)
        f = w["field"] or {}
        return {"k": f.get("k") or "", "p": f.get("p") or 0, "wind": bool(f.get("wind")), "text": w["text"], "icon": w["icon"], "until": None}

    def road_temp(cid):
        """Сколько градусов сегодня в пути — для воды и порчи еды (turntables/food.py); None — не в пути или погода выключена."""
        road, nums = rules(cid)
        row = on_road(cid) if road["weather"] else None
        return sky(data_of(row), data_of(row)["day"], nums)["t"] if row is not None else None

    a.road_temp = road_temp
    prev_sky = a.sky_now

    def sky_now(c):
        cid = c if isinstance(c, int) else c["id"] if c is not None else None
        return (road_sky(cid) if cid else None) or prev_sky(c)

    a.sky_now = app.jinja_env.globals["sky_now"] = sky_now

    # ------------------------------------------------------------------ день: что нужно решить
    def nav_need(d, road, nums, wx=None):
        """Нужно ли сегодня искать дорогу: (Сл, из чего) или (None, [])."""
        if d["leg"] >= len(d["legs"]):
            return None, []
        dc, why = R.nav_dc(d, d["legs"][d["leg"]]["t"], nums, bool(wx and wx["kind"] in R.HARD_SKY))
        if dc is None or (road["nav"] == "leg" and d.get("nav_leg") == d["leg"] and not d["today"].get("nav")):
            return None, []
        return dc, why

    def hard(d, n, nums):
        """Непогода, которой вчера не было."""
        now_, was = sky(d, n, nums), sky(d, n - 1, nums) if n > 1 else None
        return now_["kind"] in R.HARD_SKY and (was is None or was["kind"] != now_["kind"])

    def events(d, road, nums):
        """Из-за чего сегодня стоит остановиться — короткими словами."""
        out, t = [], d["today"]
        if t.get("meet") is not None and t["meet"] >= nums["meet_from"]:
            out.append("Встреча")
        out += t.get("woes") or []
        wx = sky(d, d["day"], nums) if road["weather"] else None
        if nav_need(d, road, nums, wx)[0] is not None:
            out.append("Нужно искать дорогу")
        if R.march(d, nums):
            out.append(f"Идут дольше {R.hours_word(nums['day_hours'])}" if nums["day_hours"] != 1 else "Идут дольше часа")
        if wx and hard(d, d["day"], nums):
            out.append(wx["word"].capitalize())
        return out

    def day_line(m, d, nums):
        """Ломаная, по которой отряд пройдёт за день из точки d["at"]."""
        gm_ = geo(m)
        if gm_ is None or d["leg"] >= len(d["legs"]):
            return []
        r, line = R.go_along(d["at"], d["leg"], d["legs"], R.day_hours(d, nums), d, gm_, nums), [tuple(d["at"])]
        for leg in d["legs"][d["leg"]:r["leg"] + 1]:
            line += R.way(line[-1], leg, gm_)[1:]
        return R.cut(line, r["miles"], gm_)

    def new_today(m, d):
        """Утро: чистый день, климат там, где отряд проснулся, следующий вписанный бросок встречи."""
        cid, meets = m["campaign_id"], d.get("meets") or []
        d.setdefault("clims", {})[str(d["day"])] = clime(m, d, d["at"])
        d["today"] = {"meet": meets.pop(0) if meets else None, "eff": 0.0, "clock": 0,
                      "rest0": get_db().execute("SELECT COALESCE(MAX(id), 0) FROM rests").fetchone()[0]}
        d["meets"], d["t0"] = meets, world_time(cid)
        woes, was = a.woes_on(m, day_line(m, d, rules(cid)[1]), geo(m)), d.get("woes") or []
        d["woes"], d["today"]["woes"] = [w["id"] for w in woes], [w["t"] for w in woes if w["id"] not in was]      # беды, в которые отряд входит сегодня

    def night_of(cid, d):
        """Как прошла ночь: '' — ещё не ложились, open, closed или broken — последний долгий отдых этого дня."""
        r = get_db().execute("SELECT status FROM rests WHERE campaign_id = ? AND kind = 'long' AND id > ? ORDER BY id DESC LIMIT 1",
                             (cid, d["today"].get("rest0") or 0)).fetchone()
        return r["status"] if r else ""

    # ------------------------------------------------------------------ день идёт
    def tick(cid, minutes, snap):
        """Часы мира вперёд: сроки эффектов, свет, рассвет — как при любом сдвиге времени. → строки, что у кого закончилось."""
        wt = world_time(cid)
        if wt is None or minutes <= 0:
            return []
        snap.wtime(cid)
        get_db().execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + minutes, cid))
        g.clock_snap, g.clock_notes = snap, []
        a.world_time_moved(cid, wt, wt + minutes)
        a.shapes_expire(cid, wt + minutes)
        g.pop("clock_snap", None)
        return g.pop("clock_notes", [])

    def walk(m, d, snap, notes, stop):
        """Дневной переход (или его остаток): фишка вперёд, часы, пройденные точки — в путь отряда. stop — встать у первой точки.
        → названия пройденных точек."""
        cid, t, road, nums = m["campaign_id"], d["today"], *rules(m["campaign_id"])
        if t.get("out"):
            return []
        slow, lost, hours = bool(t.get("slow")), min(t.get("lost") or 0, R.hours_of(d, nums)), R.hours_of(d, nums)
        whole, full = R.day_hours(d, nums, lost, slow), R.day_hours(d, nums, 0, slow)
        r = R.go_along(d["at"], d["leg"], d["legs"], max(0.0, whole - t["eff"]), d, geo(m), nums, stop)
        seen_part = r["used"] if r["passed"] or r["done"] else full - (t["eff"] if t["eff"] else 0)
        seen = R.seen_after(d, r, seen_part, geo(m), nums)
        real = lambda eff: lost + (hours - lost) * min(1.0, eff / whole) if whole else float(hours)      # noqa: E731
        cap = lambda h: h if hours <= WALK_CAP or r["done"] else min(h, WALK_CAP)      # noqa: E731
        base, names = t["eff"], []
        for i, used in r["passed"]:
            leg = d["legs"][i]
            notes += tick(cid, int(round(cap(real(base + used)) * 60)) - t["clock"], snap)
            t["clock"] = max(t["clock"], int(round(cap(real(base + used)) * 60)))
            pid = get_db().execute("INSERT INTO map_path (map_id, x, y, label, world_time, created_at, via) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                   (m["id"], leg["x"], leg["y"], leg["label"], world_time(cid), a.now(), json.dumps(leg["via"][1:]) if leg.get("via") else "")).lastrowid
            snap._add(f"row:map_path:{pid}", None)
            names.append(leg["label"])
            d["from"] = [leg["x"], leg["y"]]
        t["eff"] += r["used"]
        if not r["passed"] or not (stop or r["done"]):
            t["eff"] = whole
        end = int(round(cap(real(t["eff"])) * 60))
        notes += tick(cid, end - t["clock"], snap)
        t["clock"] = max(t["clock"], end)
        t["out"] = t["eff"] >= whole - 1e-6
        d.update(at=r["at"], seen=seen, leg=r["leg"], walked=d.get("walked", 0) + r["miles"])
        t["miles"] = t.get("miles", 0) + r["miles"]
        if not r["done"] and t.get("nav") != "lost" and not r["passed"]:
            d["nav_leg"] = r["leg"]                   # день прошёл и отряд не сбился: на этом отрезке дорога известна
        elif r["passed"]:
            d.pop("nav_leg", None)
        return names

    def evening(cid, d, snap, notes):
        """До ночи: свободный вечер проходит, чтобы проснуться утром в час выхода."""
        wt = world_time(cid)
        if wt is not None and d.get("t0") is not None:
            notes += tick(cid, d["t0"] + DAY - NIGHT - wt, snap)

    def sleep(cid, d, snap, notes):
        """Ночь и утро. Ночёвки «сами» — спокойный долгий отдых всем живым; уже отдыхали в окне «Отдых» — только часы до утра."""
        road, _ = rules(cid)
        if not night_of(cid, d) and road["rest"] == "auto":
            evening(cid, d, snap, notes)
            chars = [p["ch"] for p in members(cid) if p["ch"]]
            if chars:
                notes += a.night_quiet(cid, chars, snap)
        wt = world_time(cid)
        if wt is not None and d.get("t0") is not None:
            notes += tick(cid, d["t0"] + DAY - wt, snap)

    def ready(cid, d):
        """Можно ли идти дальше: бой, незавершённый отдых и незаписанные блуждания останавливают."""
        if get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone():
            raise Wrong("Идёт бой. Дорога продолжится, когда он закончится.")
        if a.night_open(cid):
            raise Wrong("Долгий отдых ещё идёт. Завершите его на «Отряде».")
        if d["today"].get("nav") == "lost" and d["today"].get("lost") is None:
            raise Wrong("Отряд сбился. Впишите, сколько часов потеряно: 1к6.")

    def go(m, row, run):
        """«Следующий день» (run = False) или «До ближайшего события»."""
        cid, d = m["campaign_id"], data_of(row)
        road, nums = rules(cid)
        ready(cid, d)
        snap, notes, hidden = a.Snapshot(), [], []
        snap.row("journeys", row["id"])
        was, first, wt0, place = list(d.get("seen") or d["at"]), d["day"], world_time(cid), here(m, d)
        queue = bool(d.get("meets")) or d["today"].get("meet") is not None
        why, done, reached, slept = [], False, "", 0
        for _ in range(RUN_DAYS if run else 1):
            t = d["today"]
            lost, miles0 = t.get("lost") or 0, d.get("walked", 0)
            names = walk(m, d, snap, notes, stop=run)
            if t.get("nav") == "lost" and d.get("walked", 0) - miles0 >= 0 and lost and not t.get("told"):
                t["told"] = 1
                hidden.append(f"🧭 День {d['day']}: отряд сбился, потеряно {R.hours_word(lost)}. Игроки этого не видят.")
            done = d["leg"] >= len(d["legs"])
            if names:
                reached = names[-1]
            if done:
                break
            if run and names:
                why = [f"{names[-1]}: отряд дошёл"]
                break
            if run and road["rest"] == "ask" and not night_of(cid, d):
                evening(cid, d, snap, notes)
                why = ["Вечер, пора вставать лагерем"]
                break
            put(row, d)                           # ужин смотрит, где отряд: в пустыне воды нет
            sleep(cid, d, snap, notes)
            slept += 1
            d["day"] += 1
            new_today(m, d)
            short = ["Еды или воды не хватило"] if a.food_lacks(cid) else []
            why = short + events(d, road, nums)
            if not run:
                break
            if not why and queue and d["today"].get("meet") is None:
                why = ["Броски на встречи кончились"]
            if why:
                break
        else:
            why = [f"Пройдено дней подряд: {RUN_DAYS}"]
        d["today"]["why"] = why
        n = d["day"] - first if not done else d["day"] - first + 1
        wt = world_time(cid)
        last = d["day"] if done or not d["today"].get("eff") == 0 else d["day"] - 1          # новое утро — день ещё не прошёл
        lines = [(f"🥾 День {first} пути" if last <= first else f"🥾 Дни {first}–{last} пути") + (f". {reached}: отряд дошёл" if reached else "")]
        if slept:
            lines.append("🌙 Ночёвки в пути: " + T.nights_text(slept) if slept > 1 else "🌙 Ночь в пути прошла")
        if wt is not None and wt != wt0:
            lines.append(f"🕯 В мире {R.date_day(wt, a.cal_cfg(cid))}, {wcal.time_text(wt)}")
        lines += list(dict.fromkeys(notes))
        if done:
            put(row, d, "done")
        else:
            put(row, d)
        lid = a.log_event(cid, lines, kind="note", undo=snap.dump())
        if hidden:
            a.log_event(cid, hidden, kind="note", gm_only=True)
        if not done and lid:
            d["undo"] = lid
            put(row, d)
        arrived = done or (run and reached)
        if road["show"] == "goal" or arrived:
            trip = {"days": max(1, n), "minutes": (wt - wt0) if wt is not None and wt0 is not None else 0}
            to = d["at"] if arrived else d["seen"]
            a.travel_event(m, {"x": was[0], "y": was[1], "label": place}, reached if arrived else f"День {d['day']}", to[0], to[1], wt0, trip, road=True)
        if done and road["weather"]:
            w = sky(d, d["day"], nums)
            a.sky_put(cid, w["field"], w["text"], w["icon"])
        return done

    def here(m, d):
        """Откуда идёт отряд: название точки, где начался отрезок."""
        i = d["leg"] - 1
        return d["legs"][i]["label"] if 0 <= i < len(d["legs"]) else d.get("start") or ""

    # ------------------------------------------------------------------ броски
    def ask(cid, ch, kind, ref, note, meta, dc=None, adv=""):
        """Окно «Мастер просит бросок» одному герою; у героя без игрока ответ впишет Мастер. Сл игрок не видит. → номер просьбы."""
        spec = a.roll_spec(ch, kind, ref)
        if not spec:
            return None
        db = get_db()
        rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                         (cid, spec[0], adv, dc, note[:200], a.now(), json.dumps(meta, ensure_ascii=False))).lastrowid
        db.execute("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", (rid, ch["id"], spec[1]))
        return rid

    def drop_rolls(jid, only=None):
        """Закрыть неотвеченные просьбы этого маршрута: день прошёл, спрашивать поздно."""
        for r in get_db().execute("SELECT id, meta FROM roll_requests WHERE closed = 0 AND meta LIKE '%\"journey\"%'").fetchall():
            meta = json.loads(r["meta"] or "{}")
            if meta.get("journey") == jid and (only is None or meta.get("what") == only):
                get_db().execute("UPDATE roll_requests SET closed = 1 WHERE id = ?", (r["id"],))

    def nav_done(d, total, dc):
        ok = total >= dc
        d["today"].update(nav="ok" if ok else "lost", total=total)
        if ok:
            d["today"]["lost"], d["nav_leg"] = None, d["leg"]
        else:
            d.pop("nav_leg", None)

    def answered(cid, meta, total, dc, chid):
        """Ответ на окно «Мастер просит бросок» (app.roll_answer → ROLL_HOOKS): дорога или спасбросок за лишний час."""
        if not meta.get("journey"):
            return
        row = get_db().execute("SELECT * FROM journeys WHERE id = ? AND status = 'road'", (meta["journey"],)).fetchone()
        if row is None:
            return
        d = data_of(row)
        if d.get("day") != meta.get("day"):
            return
        if meta.get("what") == "nav":
            nav_done(d, total, meta["dc"])
        elif meta.get("what") == "hunt":
            d["today"].setdefault("hunt", {}).setdefault(f"pc:{chid}", {}).update(total=total, ok=total >= meta["dc"])
        elif meta.get("what") == "march":
            got = d["today"].setdefault("march", {}).setdefault(str(chid), {})
            got[str(meta["hour"])] = {"rid": meta.get("rid"), "total": total, "ok": total >= dc}
            if total < dc:
                snap = a.Snapshot().char(chid)
                ch, st = a.get_character(chid), a.load_char_state(chid)
                st["exhaustion"] = min(6, st["exhaustion"] + 1)
                a.save_char_state(chid, st)
                a.log_event(cid, f"🥾 {ch['name']}: устал в дороге, истощение {st['exhaustion']}", kind="note", undo=snap.dump())
        put(row, d)

    a.ROLL_HOOKS.append(answered)

    a.road_ask = ask

    # ------------------------------------------------------------------ поиск еды (Руководство Мастера, глава 5)
    def food_view(cid, d, people, nums, leg):
        """Строка «Еда и вода» дня пути — только Мастеру. None — кампания еду не считает."""
        chip, t = a.food_chip(cid), d["today"]
        if chip is None or not chip["on"]:
            return None
        got, hunt = t.get("hunt") or {}, []
        for p in people:
            if p["ch"] and job_of(d, p["key"])["job"] == "food":
                x = got.get(p["key"]) or {}
                hunt.append({"key": p["key"], "name": p["name"], "state": "" if not x else "ask" if x.get("total") is None else "ok" if x.get("ok") else "none",
                             "total": x.get("total"), "took": x.get("took"), "url": url_for("roll_answer", rid=x["rid"], chid=p["id"]) if x.get("rid") and x.get("total") is None else ""})
        return {"text": chip["text"], "miss": chip["miss"], "water": chip["water"], "wet": chip["wet"], "place": chip["place"], "due": chip["due"], "hunt": hunt,
                "dc": nums[F.FORAGE.get(leg["t"], "forage2")]}

    def forage(cid, row, d, nums):
        """«Бросок»: Выживание всем, кто ищет еду. Сл — по местности."""
        t, leg = d["today"], d["legs"][min(d["leg"], len(d["legs"]) - 1)]
        dc, who = nums[F.FORAGE.get(leg["t"], "forage2")], [p for p in members(cid) if p["ch"] and job_of(d, p["key"])["job"] == "food"]
        if not who:
            raise Wrong("Никто не ищет еду. Дело выбирают ниже, в «Дела, порядок и темп».")
        drop_rolls(row["id"], "hunt")
        t["hunt"] = {p["key"]: {"rid": ask(cid, p["ch"], "skill", "survival", "Найти еду", {"journey": row["id"], "day": d["day"], "what": "hunt", "dc": dc}, dc=dc)} for p in who}

    def hunted(cid, row, d, key, food, water):
        """Нашли: 1к6 фунтов еды и 1к6 галлонов воды, к каждому прибавляется Мудрость."""
        x = (d["today"].get("hunt") or {}).get(key)
        p = next((p for p in members(cid) if p["key"] == key and p["ch"]), None)
        if not x or not x.get("ok") or x.get("took") or p is None:
            raise Wrong("Сначала нужен успешный бросок.")
        if food not in range(1, 7) or water not in range(1, 7):
            raise Wrong("Впишите два числа с к6: еда и вода.")
        x["took"] = a.food_found(cid, p["ch"], food, water, a.Snapshot().row("journeys", row["id"]))

    # ------------------------------------------------------------------ что видно
    def sky_view(w):
        return {"icon": w["icon"], "text": w["text"], "kind": w["kind"]}

    def legs_view(m, d, start, nums):
        gm_ = geo(m)
        far = R.leg_miles(start, d["legs"], gm_) if gm_ else [0] * len(d["legs"])
        out = [{"x": x["x"], "y": x["y"], "label": x["label"], "t": x["t"], "color": R.TERRAIN[x["t"]]["color"], "road": x["t"] in R.ROADS,
                "miles": R.miles(mi) if gm_ else ""} for x, mi in zip(d["legs"], far)]
        for x, v in zip(d["legs"], out):                 # way — дорога до точки, mix — чего на отрезке сколько, если местность разная
            if x.get("via"):
                v["way"] = x["via"][1:]
            if x.get("mix"):
                v["mix"] = ", ".join(f"{R.TERRAIN[k]['name'].lower()} {round(p * 100)} %" for k, p in x["mix"] if k in R.TERRAIN and p >= .1)
        return out

    def on_way(m, d, at):
        """Дорога под ногами отряда: сколько по ней пройдено на этом отрезке (trail) и сколько до его конца (ahead)."""
        leg, g_ = d["legs"][min(d["leg"], len(d["legs"]) - 1)], geo(m) or (m["w"], m["h"], 1)
        return [R.gone(at, leg, g_), [list(p) for p in R.way(at, leg, g_)[1:-1]]] if leg.get("via") else [[], []]

    def plan_view(m, c, d):
        road, nums = rules(c["id"])
        p, gm_ = last_point(m["id"]), geo(m)
        out = {"status": "plan", "scale": bool(gm_), "start": bool(p), "go": R.go_key(d.get("go")), "speed": d.get("speed") or "",
               "hours": R.hours_of(d, nums), "gallop": bool(d.get("gallop")), "scout": d.get("scout") or "", "aids": bool(d.get("aids")),
               "climate": d["climate"], "drawn": a.world_of(m["id"]) is not None, "season": d["season"], "leave": d.get("leave") or "",
               "legs": legs_view(m, d, (p["x"], p["y"]) if p else (0, 0), nums)}
        if p:
            out["from"] = [p["x"], p["y"]]
        if gm_ and p and d["legs"]:
            tot = R.total((p["x"], p["y"]), d["legs"], d, gm_, nums)
            wt = c["world_time"]
            t0 = wt if wt is None or leave_now(d, wt) else morning(wt)
            out["total"] = {"miles": R.miles(tot["miles"]), "days": R.days(tot["days"]), "n": tot["days"]}
            if wt is not None:
                at = t0 + tot["minutes"]
                out["total"].update(arrive=R.date_day(at, a.cal_cfg(c["id"])), time=wcal.time_text(at))
            way, at_ = [(p["x"], p["y"])], (p["x"], p["y"])
            for leg in d["legs"]:
                way, at_ = way + R.way(at_, leg, gm_)[1:], (leg["x"], leg["y"])
            out["woes"] = [{"t": w["t"], "miles": R.miles(w["miles"])} for w in a.woes_on(m, way, gm_)]
            if road["weather"]:
                start = (p["x"], p["y"])
                out["wx"] = sky_view(sky(dict(d, clims={"1": clime(m, d, start)}), 1, nums))
                if d["climate"] == "map":
                    out["climes"] = climes(m, d, start, gm_)
        if c["world_time"] is not None:
            out["now"] = wcal.time_text(c["world_time"])
            out["leave"] = "now" if leave_now(d, c["world_time"]) else "morning"
        return out

    def leave_now(d, wt):
        """Выйти сейчас или утром: по выбору Мастера; не выбрал — утром, если уже за полдень."""
        return d["leave"] == "now" if d.get("leave") in ("now", "morning") else 4 * 60 <= wt % DAY <= 12 * 60

    def morning(wt):
        t = wt - wt % DAY + MORNING
        return t if t >= wt else t + DAY

    def gm_view(m, c, row):
        """Всё о дороге — только Мастеру."""
        d = data_of(row)
        if row["status"] == "plan":
            return dict(plan_view(m, c, d), id=row["id"])
        cid, (road, nums), t = c["id"], rules(c["id"]), d["today"]
        gm_, leg = geo(m), d["legs"][min(d["leg"], len(d["legs"]) - 1)]
        tr, wx = R.TERRAIN[leg["t"]], sky(d, d["day"], nums) if road["weather"] else None
        lost = t.get("lost") or 0
        rest = R.go_along(d["at"], d["leg"], d["legs"], max(0.0, R.day_hours(d, nums, lost, t.get("slow")) - t["eff"]), d, gm_, nums) if gm_ else None
        more = 0 if rest is None or rest["done"] else R.left_days(rest["at"], rest["leg"], d["legs"], d, gm_, nums)[0]
        left = sum(R.leg_miles(d["at"], d["legs"][d["leg"]:], gm_)) if gm_ else 0
        people = members(cid)
        out = {"status": "road", "id": row["id"], "day": d["day"], "days": d["day"] + more, "at": d["at"], "seen": d.get("seen") or d["at"], "leg": d["leg"],
               "start": d.get("start") or "", "legs": legs_view(m, d, d.get("origin") or d["at"], nums), "origin": d.get("origin"),
               "key": R.go_key(d.get("go")), "to": leg["label"], "goal": d["legs"][-1]["label"], "terrain": tr["name"], "go": R.go_name(d.get("go"), T.speed_of(d.get("speed"))),
               "hours": R.hours_of(d, nums), "walked": round(d.get("walked", 0)), "all": R.miles(d.get("walked", 0) + left), "out": bool(t.get("out")),
               "why": t.get("why") or [], "scale": bool(gm_), "rows": {}}
        out["trail"], out["ahead"] = on_way(m, d, d["at"])
        out["woes"] = [] if t.get("out") else list({w["k"]: {"k": w["k"], "t": w["kind"]} for w in a.woes_on(m, day_line(m, d, nums), gm_)}.values())
        if d.get("undo"):
            last = a.last_undoable(cid)
            out["undo"] = bool(last and last["id"] == d["undo"])
        if wx:
            out["wx"] = dict(sky_view(wx), rules=wx["rules"], short=wx["short"], hard=wx["kind"] in R.HARD_SKY, slow=bool(t.get("slow")),
                             climate=d["climate"], drawn=a.world_of(m["id"]) is not None, clime=GW.CLIMATE_NAMES[(d.get("clims") or {}).get(str(d["day"])) or clime(m, d, d["at"])])
        # дорога
        dc, why = nav_need(d, road, nums, wx)
        if dc is not None or t.get("nav"):
            who = next((p for p in people if p["key"] == d.get("scout")), None)
            n = {"dc": t.get("nav_dc") or dc, "from": why, "who": who["name"] if who else "", "state": t.get("nav") or "", "total": t.get("total"),
                 "lost": t.get("lost"), "aids": bool(d.get("aids"))}
            if n["state"] == "ask" and t.get("nav_rid"):
                n["url"] = url_for("roll_answer", rid=t["nav_rid"], chid=who["id"]) if who and who["ch"] else ""
            out["rows"]["nav"] = n
        # часы сверх обычных
        over = R.march(d, nums)
        if over:
            got, names = t.get("march") or {}, {str(p["id"]): p["name"] for p in people if p["ch"]}
            out["rows"]["march"] = {"usual": R.hours_word(nums["day_hours"]), "saves": over, "asked": bool(t.get("march")), "heroes": [
                {"name": names[k], "rolls": [dict(v, hour=int(h), url="" if v.get("total") is not None else url_for("roll_answer", rid=v["rid"], chid=int(k)))
                                             for h, v in sorted(x.items(), key=lambda p: int(p[0]))]} for k, x in got.items() if k in names]}
        # встреча
        meet = {"n": t.get("meet"), "from": nums["meet_from"], "next": d.get("meets") or [], "hit": t.get("meet") is not None and t["meet"] >= nums["meet_from"],
                "dice": R.distance_text(leg["t"]), "seen": tr["dice"] is None, "dist": t.get("dist"), "land": tr["name"].lower()}
        if meet["hit"]:
            meet["notice"] = notice(d, people, road, nums)
            now, kind = on_map(m["id"]), R.WILD[leg["t"]]
            meet["build"] = url_for("plan_new", cid=cid, kind="cave" if kind == "cave" else "road", theme=kind, season="summer" if d["season"] == "spring" else d["season"], way=now["id"])
            meet["fields"] = [{"id": r["id"], "title": r["title"]} for r in get_db().execute(
                "SELECT id, title FROM campaign_maps WHERE campaign_id = ? AND kind = 'field' ORDER BY title COLLATE NOCASE, id", (cid,))]
            meet["groups"] = [{"id": r["id"], "title": r["title"]} for r in get_db().execute(
                "SELECT id, title FROM vtt_groups WHERE campaign_id = ? ORDER BY title COLLATE NOCASE, id", (cid,))]
            f = get_db().execute("SELECT id, title FROM campaign_maps WHERE id = ? AND campaign_id = ?", (t.get("field") or 0, cid)).fetchone()
            if f:
                meet["field"] = {"title": f["title"], "url": url_for("campaign_map", cid=cid, f=f["id"])}
        out["rows"]["meet"] = meet
        out["rows"]["camp"] = {"state": night_of(cid, d), "auto": road["rest"] == "auto", "url": url_for("party", cid=cid) + "#rest-long"}
        fd = food_view(cid, d, people, nums, leg) if road["jobs"] or a.food_chip(cid) else None
        if fd:
            out["rows"]["food"] = fd
        if road["jobs"]:
            out["crew"] = crew(d, people)
        return out

    def notice(d, people, road, nums):
        """Кто заметит опасность: пассивное Восприятие тех, кто следит, по местам в строю (Книга игрока, с. 182–183)."""
        fast = R.on_foot(d.get("go")) and R.goes(d.get("go"))[1] == "fast" if d.get("go") else False
        out = []
        for k, name in R.ROWS:
            got = [(p["pp"] - (nums["fast_perc"] if fast else 0), p["name"]) for p in people
                   if p["pp"] is not None and job_of(d, p["key"])["row"] == k and (job_of(d, p["key"])["job"] == "watch" or not road["jobs"])]
            if got:
                out.append({"row": name if road["jobs"] else "Лучшее в отряде", "pp": max(got)[0], "who": max(got)[1]})
        return {"rows": out, "fast": nums["fast_perc"] if fast else 0,
                "busy": [f"{p['name']} {R.JOB[job_of(d, p['key'])['job']]['name'].lower()}" for p in people if job_of(d, p["key"])["job"] != "watch"] if road["jobs"] else []}

    def crew(d, people, uid=None):
        """Дела в пути. uid — смотрит игрок: чужие видны, но менять можно только своё; тайных героев не показываем."""
        out = []
        for p in people:
            if uid is not None and p["ch"] is not None and p["ch"].get("unknown") and p["owner"] != uid:
                continue
            name = p["name"]
            if uid is not None and p["ch"] is None and p["owner"] != uid:      # НПС глазами тех, кто его не ведёт: как на «Отряде»
                if p["pub"] is None:
                    continue
                name = p["pub"]
            out.append(dict(job_of(d, p["key"]), key=p["key"], name=name, mine=uid is None or p["owner"] == uid, hunt=bool(d.get("food_on") and p["ch"])))
        return out

    def pl_view(m, c, row, uid=None):
        """Что о дороге видят игроки и телевизор: день, линия до цели, погода, дела. Ни потерянных часов, ни проверок, ни встреч,
        ни оставшихся миль и дней здесь нет и быть не должно (tests/test_journey.py)."""
        if row is None or row["status"] != "road" or not m["published"]:
            return None
        d, (road, nums) = data_of(row), rules(c["id"])
        seen = d.get("seen") or d["at"]
        out = {"status": "road", "day": d["day"], "x": seen[0], "y": seen[1], "goal": "", "route": []}
        out["trail"], ahead = on_way(m, d, seen)
        if road["show"] == "goal":
            out["goal"] = d["legs"][-1]["label"]
            for i, x in enumerate(d["legs"][d["leg"]:]):
                out["route"] += (ahead if i == 0 else (x.get("via") or [])[1:]) + [[x["x"], x["y"]]]
        if road["weather"]:
            out["wx"] = sky_view(sky(d, d["day"], nums))
        if road["jobs"] and uid:
            out["crew"] = crew(d, members(c["id"]), uid)
        return out

    def payload(m):
        """Для map_payload: journey — Мастеру, road — глазами игроков (её же берёт телевизор, даже в предпросмотре Мастера)."""
        if m["kind"] != "world":
            return {}
        row = on_map(m["id"])
        if row is None:
            return {}
        c = a.get_campaign(m["campaign_id"])
        user = a.current_user()
        out = {"road": pl_view(m, c, row, user["id"] if user and not a.is_admin() else None)}
        if a.is_admin():
            out["journey"] = gm_view(m, c, row)
        return out

    a.journey_payload, a.journey_on_road, a.journey_on_map, a.journey_data = payload, on_road, on_map, data_of

    def options(c):
        """Списки для окон Мастера — один раз на страницу."""
        road, nums = rules(c["id"])
        return {"terrains": R.terrain_options(nums), "goes": R.go_groups(), "usual": nums["day_hours"], "climates": [[k, n] for k, n, _ in GW.CLIMATES],
                "seasons": [[k, n] for k, n in GW.SEASONS], "ships": {k: v["hours"] for k, v in R.RIDE.items() if v["hours"]},
                "skies": [["clear", "Ясно"], ["overcast", "Пасмурно"], ["fog", "Туман"], ["light", "Мелкие осадки"], ["heavy", "Сильные осадки"], ["storm", "Буря"]],
                "people": [{"key": p["key"], "name": p["name"]} for p in members(c["id"]) if p["ch"]],
                "jobs": [[k, n, i] for k, n, i in R.JOBS], "ranks": R.ROWS, "road": road, "cid": c["id"], "undo": url_for("undo_last", cid=c["id"]), "party": url_for("party", cid=c["id"])}

    app.jinja_env.globals["journey_options"] = options

    def strip(cid):
        """Строка «Отряд в пути» на странице отряда: день и погода всем, ссылка на карту. None — отряд не в пути."""
        row = on_road(cid)
        if row is None:
            return None
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (row["map_id"],)).fetchone()
        if m is None or not (a.is_admin() or m["published"]):
            return None
        d, (road, nums) = data_of(row), rules(cid)
        w = sky(d, d["day"], nums) if road["weather"] else None
        return {"day": d["day"], "goal": d["legs"][-1]["label"] if a.is_admin() or road["show"] == "goal" else "", "wx": sky_view(w) if w else None,
                "url": url_for("campaign_map", cid=cid, m=m["id"]) + ("#day" if a.is_admin() else "")}

    app.jinja_env.globals["journey_strip"] = strip

    # ------------------------------------------------------------------ действия
    def fresh(c, m):
        season = wcal.split(c["world_time"], a.cal_cfg(c["id"]))["season"] if c["world_time"] is not None else ""
        return {"legs": [], "jobs": {}, "today": {}, "go": "walk:normal", "climate": "map" if a.world_of(m["id"]) is not None else "temperate", "season": season if season in GW.SEASON_NAMES else "summer",
                "seed": GW.G.new_seed()}

    def point_label(m, x, y):
        """Точка рядом с отмеченным местом берёт его имя и встаёт точно в него."""
        best, near = None, .025
        for p in get_db().execute("SELECT x, y, title FROM map_places WHERE map_id = ?", (m["id"],)):
            far = ((p["x"] - x) ** 2 + ((p["y"] - y) * m["h"] / m["w"]) ** 2) ** .5
            if far < near:
                best, near = p, far
        return (best["x"], best["y"], best["title"]) if best else (x, y, "")

    def lay(m, legs, i, go, terrain=None):
        """Отрезок i на нарисованной карте: по дороге, если она ведёт туда же, и местность с карты. terrain — её выбрал Мастер:
        «Дорога …» — идём по дороге, «Море» — морским путём, остальное — напрямик. Судно ходит только морскими путями, пеший
        садится на судно, когда по прямой море. На загруженной картинке ничего не меняется."""
        w, leg = a.world_of(m["id"]), legs[i]
        p = legs[i - 1] if i else last_point(m["id"])
        leg.pop("via", None)
        leg.pop("mix", None)
        if terrain:
            leg["t"], leg["own"] = terrain, 1
        if w is None or p is None:
            return
        start, end = (p["x"], p["y"]), (leg["x"], leg["y"])
        ship, own = R.RIDE.get(R.goes(go)[0], {}).get("kind") == "ship", leg["t"] if leg.get("own") else ""
        via = w.along(start, end) if own in R.ROADS or not own and not ship else None
        if own == "sea" or not own and (ship or not via and w.leg(start, end)[0] == "sea"):
            via = w.along(start, end, sea=True)
        if via:
            leg["via"] = via[:-1]
        if not leg.get("own"):
            leg["t"], parts = w.leg(start, end, via=via)
            if not via and max(parts.values()) < .85:
                leg["mix"] = [[k, round(v, 2)] for k, v in parts.items()]

    def edit_plan(m, c, row, act, f):
        db = get_db()
        d = data_of(row) if row else fresh(c, m)
        legs, i = d["legs"], f.get("i", type=int)
        if act == "add":
            x, y = a._frac(f.get("x")), a._frac(f.get("y"))
            if x is None or y is None:
                raise Wrong("Не удалось определить место на карте.")
            if last_point(m["id"]) is None:
                raise Wrong("Сначала отметьте, где отряд: «Отряд сюда».")
            if len(legs) >= R.MAX_LEGS:
                raise Wrong(f"В маршруте не больше {R.MAX_LEGS} точек.")
            x, y, label = point_label(m, x, y)
            legs.append({"x": x, "y": y, "label": label or f"Точка {len(legs) + 1}", "t": legs[-1]["t"] if legs else "road"})
            lay(m, legs, len(legs) - 1, d.get("go"))
        elif act == "pop":
            if legs:
                legs.pop()
        elif act == "leg":
            if i is None or not 0 <= i < len(legs):
                raise Wrong("Этой точки уже нет.")
            if f.get("t") in R.TERRAIN:
                lay(m, legs, i, d.get("go"), f["t"])
            if "label" in f:
                legs[i]["label"] = " ".join(f["label"].split())[:60] or f"Точка {i + 1}"
            if f.get("drop") == "1":
                legs.pop(i)
                if i < len(legs):
                    lay(m, legs, i, d.get("go"))
        elif act == "set":
            _, nums = rules(c["id"])
            if "go" in f:
                was, d["go"] = d.get("go"), R.go_key(f["go"])
                if R.usual_hours(was, nums) != R.usual_hours(d["go"], nums):
                    d.pop("hours", None)
                if R.RIDE.get(R.goes(was)[0], {}).get("kind") != R.RIDE.get(R.goes(d["go"])[0], {}).get("kind"):
                    for k in range(len(legs)):           # сели на судно или сошли с него: путь ложится заново
                        lay(m, legs, k, d["go"])
            if "hours" in f:
                d["hours"] = max(1, min(24, f.get("hours", type=int) or R.usual_hours(d.get("go"), nums)))
            if "speed" in f:
                d["speed"] = f["speed"].strip()[:8] if T.speed_of(f["speed"]) else ""
            for k in ("gallop", "aids"):
                if k in f:
                    d[k] = 1 if f[k] == "1" else 0
            if "scout" in f:
                d["scout"] = f["scout"] if f["scout"] in {p["key"] for p in members(c["id"]) if p["ch"]} else ""
            if f.get("climate") in GW.CLIMATE_NAMES or f.get("climate") == "map" and a.world_of(m["id"]) is not None:
                d["climate"] = f["climate"]
            if f.get("season") in GW.SEASON_NAMES:
                d["season"] = f["season"]
            if f.get("leave") in ("now", "morning"):
                d["leave"] = f["leave"]
        if row is None:
            db.execute("INSERT INTO journeys (campaign_id, map_id, status, data, created_at) VALUES (?, ?, 'plan', ?, ?)",
                       (c["id"], m["id"], json.dumps(d, ensure_ascii=False), a.now()))
        elif not legs and act in ("pop", "leg"):
            db.execute("DELETE FROM journeys WHERE id = ?", (row["id"],))
        else:
            put(row, d)

    def leave(m, c, row):
        """«В путь»."""
        cid, d, (road, nums) = c["id"], data_of(row), rules(c["id"])
        p = last_point(m["id"])
        if geo(m) is None:
            raise Wrong("Масштаб карты не задан. Он в меню «⋯» под картой: линейка или мили.")
        if p is None:
            raise Wrong("Сначала отметьте, где отряд: «Отряд сюда».")
        if not d["legs"]:
            raise Wrong("Отметьте на карте, куда идёт отряд.")
        if on_road(cid) is not None:
            raise Wrong("Отряд уже в пути на другой карте.")
        if d["go"] == "own" and not T.speed_of(d.get("speed")):
            raise Wrong("Впишите скорость: сколько миль в час.")
        snap = a.Snapshot()
        snap.row("journeys", row["id"])
        notes, wt = [], c["world_time"]
        if wt is not None and not leave_now(d, wt):
            notes += tick(cid, morning(wt) - wt, snap)
        d.update(day=1, at=[p["x"], p["y"]], seen=[p["x"], p["y"]], origin=[p["x"], p["y"]], leg=0, walked=0, start=p["label"] or "")
        d["from"] = [p["x"], p["y"]]
        if not d.get("scout"):
            best = max((q for q in members(cid) if q["ch"]), key=lambda q: (a.roll_spec(q["ch"], "skill", "survival") or ("", -99))[1], default=None)
            d["scout"] = best["key"] if best else ""
        new_today(m, d)
        d["today"]["why"] = events(d, road, nums)
        put(row, d, "road")
        goal = f": {d['legs'][-1]['label']}" if road["show"] == "goal" and m["published"] else ""
        a.log_event(cid, ["🥾 Отряд вышел в путь" + goal] + notes, kind="note", undo=snap.dump())

    def new_field(m, c, d, f):
        """Встреча на поле: готовое поле или новое пустое по местности и расстоянию; отряд слева, враги — на расстоянии от него."""
        db, cid, t = get_db(), c["id"], d["today"]
        leg = d["legs"][min(d["leg"], len(d["legs"]) - 1)]
        tr, ft = R.TERRAIN[leg["t"]], t.get("dist") or 60
        fid = f.get("field", type=int)
        if fid:
            fm = db.execute("SELECT * FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field'", (fid, cid)).fetchone()
            if fm is None:
                raise Wrong("Этого поля уже нет.")
        else:
            title = f"{tr['name']}, день {d['day']}"
            cols = max(30, min(100, ft // 5 + 14))
            fid = a.vtt_blank_field(cid, title, cols, 24, tr["pattern"])
            fm = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (fid,)).fetchone()
        group = db.execute("SELECT * FROM vtt_groups WHERE id = ? AND campaign_id = ?", (f.get("group", type=int) or 0, cid)).fetchone()
        cell = float(fm["grid_px"] or 70)
        y, x = fm["h"] / 2, cell * 4
        a.vtt_place(fm, c, [(p["key"].split(":")[0], p["id"]) for p in members(cid)], x, y)
        if group:
            items = [("mon", ref, int(n)) for ref, n in json.loads(group["items"] or "[]")]
            far = min(fm["w"] - cell * 2, x + ft / (fm["grid_ft"] or 5) * cell)
            a.vtt_place(fm, c, items, far, y, hidden=True)
        met(cid, d, fid)
        return url_for("campaign_map", cid=cid, f=fid)

    def met(cid, d, fid):
        """Поле встречи выбрано: погода на нём сегодняшняя, в плашке дороги — ссылка на него."""
        (road, nums), leg = rules(cid), d["legs"][min(d["leg"], len(d["legs"]) - 1)]
        if road["weather"] and leg["t"] != "under":
            a.vtt_set_weather(get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (fid,)).fetchone(), sky(d, d["day"], nums)["field"])
        d["today"]["field"] = fid

    def built(c, jid, fid, start):
        """Поле встречи построено под местность отрезка (turntables/plan_map.py): отряд уже стоит на нём. start — клетка, откуда он выходит."""
        row = get_db().execute("SELECT * FROM journeys WHERE id = ? AND campaign_id = ? AND status = 'road'", (jid, c["id"])).fetchone()
        if row is None:
            return
        d, fm = data_of(row), get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (fid,)).fetchone()
        cell = float(fm["grid_px"] or 70)
        a.vtt_place(fm, c, [(p["key"].split(":")[0], p["id"]) for p in members(c["id"])], (start[0] + .5) * cell, (start[1] + .5) * cell)
        met(c["id"], d, fid)
        put(row, d)

    a.journey_built = built

    def on_the_road(m, c, row, act, f):
        """Действия Мастера в пути. → что добавить к ответу."""
        cid, d, (road, nums) = c["id"], data_of(row), rules(c["id"])
        t, extra = d["today"], {}
        if act in ("next", "run"):
            drop_rolls(row["id"])
            extra["done"] = go(m, row, act == "run")
            return extra
        if act == "meet":
            got = R.numbers(f.get("n"))
            if got is None:
                raise Wrong("Впишите числа с к20 через пробел: от 1 до 20.")
            t["meet"], d["meets"] = (got[0], got[1:]) if got else (None, [])
            if not (t["meet"] and t["meet"] >= nums["meet_from"]):
                t.pop("dist", None)
        elif act == "dist":
            leg = d["legs"][min(d["leg"], len(d["legs"]) - 1)]
            dice, n = R.TERRAIN[leg["t"]]["dice"], f.get("n", type=int)
            ft = n if dice is None and n and 5 <= n <= 5000 else R.distance_ft(leg["t"], n)
            if ft is None:
                raise Wrong("Впишите расстояние в футах." if dice is None else f"Впишите сумму {dice[0]}к{dice[1]}: от {dice[0]} до {dice[0] * dice[1]}.")
            t["dist"] = ft
        elif act == "field":
            extra["url"] = new_field(m, c, d, f)
        elif act == "nav":
            who = next((p for p in members(cid) if p["key"] == d.get("scout") and p["ch"]), None)
            dc, _ = nav_need(d, road, nums, sky(d, d["day"], nums) if road["weather"] else None)
            if dc is None:
                raise Wrong("Здесь дорогу искать не нужно.")
            if who is None:
                raise Wrong("Выберите, кто ищет дорогу.")
            drop_rolls(row["id"], "nav")
            t.update(nav="ask", nav_dc=dc, total=None)
            t["nav_rid"] = ask(cid, who["ch"], "skill", "survival", "Найти дорогу", {"journey": row["id"], "day": d["day"], "what": "nav", "dc": dc},
                               adv="adv" if d.get("aids") else "")
        elif act == "nav-set":                    # Мастер решил сам, без броска
            drop_rolls(row["id"], "nav")
            t.pop("total", None)
            if f.get("v") == "ok":
                t.update(nav="ok", lost=None)
                d["nav_leg"] = d["leg"]
            elif f.get("v") == "lost":
                t["nav"] = "lost"
                d.pop("nav_leg", None)
            else:
                t.pop("nav", None)
                t.pop("lost", None)
        elif act == "lost":
            n = f.get("n", type=int)
            if n is None or not 0 <= n <= 24:
                raise Wrong("Впишите, сколько часов отряд блуждал: 1к6.")
            t["lost"] = n
        elif act == "scout":
            key = f.get("key") or ""
            if key not in {p["key"] for p in members(cid) if p["ch"]}:
                raise Wrong("Такого героя в отряде нет.")
            set_job(d, key, "nav", None)
        elif act == "aids":
            d["aids"] = 1 if f.get("on") == "1" else 0
        elif act == "march":
            over, heroes = R.march(d, nums), [p["ch"] for p in members(cid) if p["ch"]]
            drop_rolls(row["id"], "march")
            t["march"] = {}
            for ch in heroes:
                got = t["march"].setdefault(str(ch["id"]), {})
                for s in over:
                    if s["hour"] <= a.tool_shoes(ch):          # сапожник починил обувь (turntables/tool_works.py)
                        continue
                    meta = {"journey": row["id"], "day": d["day"], "what": "march", "hour": s["hour"]}
                    got[str(s["hour"])] = {"rid": ask(cid, ch, "save", "con", f"{s['hour']}-й час пути за день", meta, dc=s["dc"])}
        elif act == "forage":
            forage(cid, row, d, nums)
        elif act == "hunted":
            hunted(cid, row, d, f.get("key") or "", f.get("n", type=int), f.get("w", type=int))
        elif act == "slow":
            t["slow"] = 1 if f.get("on") == "1" else 0
        elif act == "sky":
            own = d.setdefault("sky", {})
            if f.get("kind") in GW.SKY:
                own[str(d["day"])] = f["kind"]
        elif act == "climate":
            if f.get("v") in GW.CLIMATE_NAMES or f.get("v") == "map" and a.world_of(m["id"]) is not None:
                d["climate"] = f["v"]
                d.setdefault("clims", {})[str(d["day"])] = clime(m, d, d["at"])
        elif act == "hours":
            d["hours"] = max(1, min(24, f.get("n", type=int) or R.usual_hours(d.get("go"), nums)))
            if len(R.march(d, nums)) == 0:
                drop_rolls(row["id"], "march")
                t.pop("march", None)
        elif act == "go":
            d["go"] = R.go_key(f.get("go"))
            d["hours"] = R.usual_hours(d["go"], nums)
        elif act == "camp":                       # дойти до вечера и открыть окно «Отдых» на «Отряде»
            ready(cid, d)
            snap, notes, wt0 = a.Snapshot(), [], world_time(cid)
            snap.row("journeys", row["id"])
            was = list(d.get("seen") or d["at"])
            place = here(m, d)
            names = walk(m, d, snap, notes, stop=False)
            done = d["leg"] >= len(d["legs"])
            if not done:
                evening(cid, d, snap, notes)
            put(row, d, "done" if done else None)
            lines = [f"🥾 В пути, день {d['day']}: " + (f"{names[-1]}, отряд дошёл" if names else "вечер, привал")] + notes
            a.log_event(cid, lines, kind="note", undo=snap.dump())
            if names:
                a.travel_event(m, {"x": was[0], "y": was[1], "label": place}, names[-1], d["seen"][0], d["seen"][1], wt0, {"days": 1, "minutes": (world_time(cid) - wt0) if wt0 is not None else 0}, road=True)
            extra.update(done=done, url=url_for("party", cid=cid) + "#rest-long")
            return extra
        elif act == "stop":                       # остановиться там, где отряд сейчас на самом деле
            snap = a.Snapshot()
            snap.row("journeys", row["id"])
            walked = on_way(m, d, d["at"])[0]
            pid = get_db().execute("INSERT INTO map_path (map_id, x, y, label, world_time, created_at, via) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                   (m["id"], d["at"][0], d["at"][1], "", world_time(cid), a.now(), json.dumps(walked) if walked else "")).lastrowid
            snap._add(f"row:map_path:{pid}", None)
            drop_rolls(row["id"])
            put(row, d, "stopped")
            a.log_event(cid, "🥾 Отряд свернул с маршрута", kind="note", undo=snap.dump())
            return extra
        else:
            abort(400)
        put(row, d)
        return extra

    def set_job(d, key, job, rank):
        """Дело и место в строю. Дорогу ищет один: новый проводник меняет прежнего."""
        j = d["jobs"].setdefault(key, {})
        if job in R.JOB:
            j["job"] = job
            if job == "nav":
                d["scout"] = key
            elif d.get("scout") == key:
                d["scout"] = ""
        if rank in R.ROW:
            j["row"] = rank

    @app.route("/map/<int:mid>/journey", methods=["POST"])
    @a.login_required
    def journey_do(mid):
        """Маршрут и день пути. Всё, кроме дела своего героя (action = job), — только Мастеру."""
        m = a.get_map(mid)
        if m["kind"] != "world":
            abort(404)
        f, act = request.form, request.form.get("action") or ""
        c, row = a.get_campaign(m["campaign_id"]), on_map(mid)
        extra = {}
        try:
            if act == "job":
                if row is None or (row["status"] != "road" and not a.is_admin()):
                    raise Wrong("Отряд сейчас не в пути.")
                if not rules(c["id"])[0]["jobs"] or a.is_spectator():
                    abort(403)
                p = next((p for p in members(c["id"]) if p["key"] == f.get("key")), None)
                if p is None:
                    raise Wrong("Такого героя в отряде нет.")
                if not a.is_admin() and p["owner"] != a.current_user()["id"]:          # свой герой или напарник, которого ведёшь
                    abort(403)
                d = data_of(row)
                if f.get("job") == "food" and (p["ch"] is None or not d.get("food_on")):
                    raise Wrong("Еду ищет герой: проверку бросает игрок.")
                if f.get("job") == "nav" and p["ch"] is None:
                    raise Wrong("Дорогу ищет герой: проверку бросает игрок.")
                set_job(d, p["key"], f.get("job"), f.get("row"))
                put(row, d)
            elif not a.is_admin():
                abort(403)
            elif act == "leave":
                if row is None or row["status"] != "plan":
                    raise Wrong("Маршрут не собран.")
                leave(m, c, row)
            elif act == "drop":
                if row is not None and row["status"] == "plan":
                    get_db().execute("DELETE FROM journeys WHERE id = ?", (row["id"],))
            elif act in ("add", "pop", "leg", "set"):
                if row is not None and row["status"] == "road":
                    raise Wrong("Отряд уже в пути. Чтобы собрать другой маршрут, остановите этот.")
                edit_plan(m, c, row, act, f)
            else:
                if row is None or row["status"] != "road":
                    raise Wrong("Отряд сейчас не в пути.")
                if geo(m) is None:
                    raise Wrong("Масштаб карты не задан. Он в меню «⋯» под картой.")
                extra = on_the_road(m, c, row, act, f) or {}
        except Wrong as e:
            get_db().rollback()
            return {"ok": False, "error": str(e)}, 400
        a.bump(c["id"])
        get_db().commit()
        return dict({"ok": True, "data": a.map_payload(m)}, **extra)

    def moved_by_hand(m, x, y):
        """«Отряд сюда» посреди дороги: маршрут продолжается с нового места."""
        row = on_map(m["id"])
        if row is not None and row["status"] == "road":
            d = data_of(row)
            d.update(at=[x, y], seen=[x, y])
            d["from"] = [x, y]
            put(row, d)

    a.journey_moved = moved_by_hand
