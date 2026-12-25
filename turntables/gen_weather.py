"""Генератор «Погода» (страница «Генераторы», только Мастеру): небо и осадки, ветер и тепло на день или на несколько дней —
по сезону и климату. Три таблицы к20; бросок Мастера главнее, чего он не вписал — бросает сайт (на первый день; дальше
сайт бросает сам, и погода часто держится несколько дней). Таблицы и числа — простые правила этого сайта, не из книг.

Результат: строка «Погода: …» в лог кампании (всем — с уведомлением игрокам — или только Мастеру) и погода на поле
(turntables/vtt_weather.py: вид, сила, сильный ветер). Подсказки правил — те же, что у погоды на поле, плюс холод и жара.

Подключается из turntables/generators.py: install(a, K).
"""
from flask import abort, flash, redirect, render_template, request, url_for

from turntables import generators as G
from turntables import journey_rules as JR
from turntables import random_tables as RT
from turntables import rule_nums as RN
from turntables import vtt_weather as VW
from turntables import world_calendar as wcal

SEASONS = [("spring", "Весна"), ("summer", "Лето"), ("autumn", "Осень"), ("winter", "Зима")]
SEASON_NAMES = dict(SEASONS)
CLIMATES = [("temperate", "Умеренный", "леса и поля, четыре времени года"), ("cold", "Холодный север", "долгая зима, короткое лето"),
            ("hot", "Жаркий юг", "тёплая зима, знойное лето"), ("desert", "Пустыня", "сухо, днём пекло, ночью холодно"),
            ("coast", "Побережье", "сыро и ветрено, без крайностей"), ("mountains", "Горы", "холоднее, чем в долинах, ветрено")]
CLIMATE_NAMES = {k: name for k, name, _ in CLIMATES}
MAX_DAYS = 7
# броски: ключ, что бросают, кость
DEFS = [("sky", "Небо и осадки", 20), ("wind", "Ветер", 20), ("temp", "Тепло", 20)]

# небо: сколько чисел к20 у каждого вида — (ясно, облачно, пасмурно, туман, небольшие осадки, сильные осадки, буря)
SKY = ("clear", "clouds", "overcast", "fog", "light", "heavy", "storm")
SKY_COUNTS = {
    "temperate": {"spring": (5, 5, 3, 1, 4, 1, 1), "summer": (8, 5, 2, 0, 3, 1, 1), "autumn": (3, 4, 4, 2, 5, 1, 1), "winter": (4, 4, 5, 1, 4, 2, 0)},
    "cold": {"spring": (4, 4, 4, 2, 4, 2, 0), "summer": (6, 5, 3, 1, 4, 1, 0), "autumn": (3, 4, 4, 2, 4, 2, 1), "winter": (4, 3, 4, 1, 4, 3, 1)},
    "hot": {"spring": (8, 5, 2, 0, 3, 1, 1), "summer": (10, 4, 1, 0, 2, 1, 2), "autumn": (6, 5, 3, 0, 3, 2, 1), "winter": (5, 5, 4, 1, 4, 1, 0)},
    "desert": {"spring": (13, 4, 1, 0, 1, 0, 1), "summer": (15, 3, 0, 0, 0, 0, 2), "autumn": (13, 4, 1, 0, 1, 0, 1), "winter": (11, 5, 2, 0, 1, 0, 1)},
    "coast": {"spring": (4, 5, 3, 2, 4, 1, 1), "summer": (6, 6, 2, 1, 3, 1, 1), "autumn": (2, 4, 4, 2, 5, 2, 1), "winter": (3, 4, 4, 2, 4, 2, 1)},
    "mountains": {"spring": (4, 5, 3, 2, 4, 1, 1), "summer": (6, 5, 2, 1, 3, 1, 2), "autumn": (3, 4, 4, 2, 4, 2, 1), "winter": (4, 4, 3, 1, 4, 3, 1)},
}
SKY_NAMES = {"clear": "Ясно", "clouds": "Переменная облачность", "overcast": "Пасмурно", "fog": "Туман",
             "light": "Небольшие осадки: мелкий дождь, в холод — снег", "heavy": "Сильные осадки: ливень, в мороз — снегопад",
             "storm": "Буря: гроза с ливнем, в мороз — метель"}
# ветер: (от, до, ключ); где ветрено — сильный ветер чаще
WIND = {False: [(1, 8, "calm"), (9, 14, "light"), (15, 18, "fresh"), (19, 20, "strong")],
        True: [(1, 5, "calm"), (6, 11, "light"), (12, 16, "fresh"), (17, 20, "strong")]}
WINDY = ("coast", "mountains", "desert")
WIND_NAMES = {"calm": "безветрие", "light": "лёгкий ветер", "fresh": "свежий порывистый ветер", "strong": "сильный ветер"}
# тепло: (от, до, на сколько градусов от обычного, как назвать)
TEMP = [(1, 2, -10, "Намного холоднее обычного"), (3, 6, -5, "Холоднее обычного"), (7, 14, 0, "Как обычно в это время года"),
        (15, 18, 5, "Теплее обычного"), (19, 20, 10, "Намного теплее обычного")]
# обычная дневная температура, °C, и на сколько холоднее ночью
TEMP_BASE = {"temperate": {"spring": 10, "summer": 22, "autumn": 8, "winter": -5}, "cold": {"spring": 0, "summer": 12, "autumn": -2, "winter": -20},
             "hot": {"spring": 22, "summer": 32, "autumn": 24, "winter": 16}, "desert": {"spring": 28, "summer": 40, "autumn": 28, "winter": 16},
             "coast": {"spring": 11, "summer": 20, "autumn": 10, "winter": 2}, "mountains": {"spring": 3, "summer": 14, "autumn": 2, "winter": -12}}
NIGHT_DROP = {"temperate": 7, "cold": 8, "hot": 6, "desert": 18, "coast": 5, "mountains": 10}
KEEP = {"sky": 4, "wind": 3, "temp": 5}        # из десяти: как часто вчерашнее держится и сегодня
# с каких градусов холод и жара опасны и какой Сл — числа правил кампании (turntables/rule_nums.py)
COLD = "без тёплой одежды и без защиты от холода — раз в час спасбросок Телосложения Сл {cold_dc}, провал — степень истощения."
HEAT = ("без воды — раз в час спасбросок Телосложения: Сл {heat_dc} и +{heat_step} за каждый следующий час, провал — степень истощения; "
        "в среднем и тяжёлом доспехе — с помехой.")
SNOW = "Свежий глубокий снег: путь по нему — труднопроходимая местность (в «Отряд сюда» на карте — отметка «труднопроходимая»)."


def sky_rows(climate, season):
    """Таблица неба к20 для климата и сезона: [{lo, hi, label, text, kind}] — видов, которых здесь не бывает, в таблице нет."""
    out, lo = [], 1
    for kind, n in zip(SKY, SKY_COUNTS[climate][season]):
        if n:
            text = "Песчаная буря" if kind == "storm" and climate == "desert" else "Редкий короткий дождь" if kind == "light" and climate == "desert" else SKY_NAMES[kind]
            out.append({"lo": lo, "hi": lo + n - 1, "label": RT.label(lo, lo + n - 1, 20), "text": text, "kind": kind})
            lo += n
    return out


def wind_rows(climate):
    return [{"lo": lo, "hi": hi, "label": RT.label(lo, hi, 20), "text": G.cap1(WIND_NAMES[k]), "wind": k} for lo, hi, k in WIND[climate in WINDY]]


def degrees(t):
    return ("+" if t > 0 else "−" if t < 0 else "") + str(abs(t)) + "°"


def temp_rows(climate, season):
    base = TEMP_BASE[climate][season]
    return [{"lo": lo, "hi": hi, "label": RT.label(lo, hi, 20), "text": f"{name} — днём около {degrees(base + dev)}", "dev": dev}
            for lo, hi, dev, name in TEMP]


def tables(climate, season):
    return {"sky": sky_rows(climate, season), "wind": wind_rows(climate), "temp": temp_rows(climate, season)}


def temp_word(t):
    for top, word in ((-25, "трескучий мороз"), (-15, "сильный мороз"), (-5, "мороз"), (1, "около нуля"), (8, "холодно"), (15, "прохладно"),
                      (23, "тепло"), (31, "жарко"), (37, "зной")):
        if t <= top:
            return word
    return "пекло"


def sky_text(kind, t, climate):
    """Как назвать небо при такой температуре: дождь или снег, гроза или метель."""
    if kind == "light":
        return "Небольшой снег" if t <= -1 else "Мокрый снег" if t <= 2 else "Короткий дождь" if climate == "desert" else "Мелкий дождь"
    if kind == "heavy":
        return "Сильный снегопад" if t <= 0 else "Ливень"
    if kind == "storm":
        return "Песчаная буря" if climate == "desert" else "Метель" if t <= 0 else "Гроза с ливнем"
    return SKY_NAMES[kind]


def field_weather(kind, t, climate, wind):
    """Та же погода для поля (turntables/vtt_weather.py): {k, p, wind} или None — на поле «ясно»."""
    if kind == "fog":
        w = {"k": "fog", "p": 2}
    elif kind == "light":
        w = {"k": "snow" if t <= 2 else "rain", "p": 1}
    elif kind == "heavy":
        w = {"k": "blizzard" if t <= 0 else "storm", "p": 2}
    elif kind == "storm":
        w = {"k": "sand" if climate == "desert" else "blizzard" if t <= 0 else "storm", "p": 3}
    else:
        w = {"k": ""}
    return VW.clean(dict(w, wind=wind == "strong"))


def day_of(climate, season, got, jitter=0, nums=RN.BOOK):
    """Погода одного дня по трём броскам к20: got — {sky, wind, temp: (число, бросок Мастера?)}; jitter — мелкий разброс градусов."""
    tb = tables(climate, season)
    t = TEMP_BASE[climate][season] + RT.row_for(tb["temp"], got["temp"][0])["dev"] + jitter
    night = t - NIGHT_DROP[climate]
    kind = RT.row_for(tb["sky"], got["sky"][0])["kind"]
    wind = "strong" if kind == "storm" else RT.row_for(tb["wind"], got["wind"][0])["wind"]       # буря без сильного ветра не бывает
    fw = field_weather(kind, t, climate, wind)
    rules = list(VW.rules_of(fw))
    if kind in ("heavy", "storm") and t <= 0:
        rules.append(SNOW)
    if t <= nums["cold_at"] or night <= nums["cold_at"]:
        rules.append(("Лютый холод: " if t <= nums["cold_at"] else "Ночью лютый холод: ") + COLD.format(**nums))
    if t >= nums["heat_at"]:
        rules.append("Сильная жара: " + HEAT.format(**nums))
    sky = sky_text(kind, t, climate)
    return {"rolls": got, "kind": kind, "wind": wind, "t": t, "night": night, "t_text": degrees(t), "night_text": degrees(night),
            "sky_text": sky, "wind_text": WIND_NAMES[wind],
            "temp_text": temp_word(t), "field": fw, "field_title": VW.title_of(fw), "rules": rules,
            "text": f"{sky}, {WIND_NAMES[wind]}, {temp_word(t)}: днём около {degrees(t)}, ночью около {degrees(night)}."}


def forecast(climate, season, days, rolls, again, seed, nums=RN.BOOK):
    """Погода на days дней. Первый день — по броскам Мастера (чего нет — бросает сайт); дальше бросает сайт, и вчерашнее
    часто держится. Один и тот же seed даёт одну и ту же погоду."""
    out = []
    for d in range(1, days + 1):
        if d == 1:
            got = G.roll_all(DEFS, rolls, again, seed)
        else:
            got = {k: (out[-1]["rolls"][k][0] if G.site_roll(seed, f"keep-{k}-{d}", 10) <= KEEP[k] else G.site_roll(seed, f"{k}-{d}", die), False)
                   for k, _, die in DEFS}
        day = day_of(climate, season, got, G.site_roll(seed, f"jitter-{d}", 5) - 3, nums)
        day["d"] = d
        out.append(day)
    return out


def install(a, K):
    app = a.app

    def world_now(c):
        """Сезон по календарю мира (если Мастер задал время и у месяца один из четырёх обычных сезонов) и время мира."""
        wt = c["world_time"] if "world_time" in c.keys() else None
        if wt is None:
            return None, None, None
        cfg = a.cal_cfg(c["id"])
        key = wcal.split(wt, cfg)["season"]
        return (key if key in SEASON_NAMES else None), wt, cfg

    def params(f, c):
        """Климат, сезон, сколько дней, выбранный день, номер подбора и броски — из адреса или формы."""
        cal_season = world_now(c)[0]
        climate = f.get("climate") if f.get("climate") in CLIMATE_NAMES else "temperate"
        season = f.get("season") if f.get("season") in SEASON_NAMES else cal_season or "summer"
        days = RT._int(f.get("days"), None, 1, MAX_DAYS) or 1
        day = min(RT._int(f.get("day"), None, 1, MAX_DAYS) or 1, days)
        seed = RT._int(f.get("seed"), None, 1, G.SEED_MAX) or G.new_seed()
        rolls, again, raw, errors = G.read_rolls(f, DEFS)
        args = dict(G.roll_args(raw, again), climate=climate, season=season, days=days, seed=seed)
        return {"climate": climate, "season": season, "days": days, "day": day, "seed": seed, "rolls": rolls, "again": again, "raw": raw,
                "errors": errors, "args": args, "cal_season": cal_season}

    def fields_of(cid):
        """Поля кампании для «Поставить на поле»; первым — поле идущего боя."""
        db = a.get_db()
        cb = db.execute("SELECT map_id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        rows = db.execute("SELECT id, title FROM campaign_maps WHERE campaign_id = ? AND kind = 'field' ORDER BY title COLLATE NOCASE, id", (cid,)).fetchall()
        return sorted(({"id": r["id"], "title": r["title"], "combat": bool(cb and cb["map_id"] == r["id"])} for r in rows), key=lambda r: not r["combat"])

    @app.route("/campaign/<int:cid>/generators/weather")
    @a.admin_required
    def gen_weather(cid):
        """Погода: броски Мастера и то, что дополнил сайт. Только читает — в лог пишет gen_weather_tell, на поле ставит gen_weather_field."""
        c = a.get_campaign(cid)
        p = params(request.args, c)
        days = forecast(p["climate"], p["season"], p["days"], p["rolls"], p["again"], p["seed"], a.campaign_rules(cid)["nums"]) if not p["errors"] else []
        picked = days[p["day"] - 1] if days else None
        _, wt, cfg = world_now(c)
        for d in days:
            d["on"] = d is picked
            d["date"] = wcal.date_text(wt + (d["d"] - 1) * wcal.DAY, cfg, year=False) if wt is not None else ""
        tb = tables(p["climate"], p["season"])
        if picked:
            for k, _, _ in DEFS:
                for r in tb[k]:
                    r["on"] = r["lo"] <= picked["rolls"][k][0] <= r["hi"]
        args = p["args"]
        return render_template("gen_weather.html", c=c, p=p, args=args, climates=CLIMATES, seasons=SEASONS, defs=DEFS, max_days=MAX_DAYS,
                               days=days, picked=picked, tables=tb, fields=fields_of(cid) if picked else [],
                               more=dict(args, seed=G.new_seed()), fresh={k: args[k] for k in ("climate", "season", "days")},
                               again={k: url_for("gen_weather", cid=cid, **G.again_args(args, k, p["again"])) for k, _, _ in DEFS},
                               cal_season=SEASON_NAMES.get(p["cal_season"], ""), base=degrees(TEMP_BASE[p["climate"]][p["season"]]),
                               climate_name=CLIMATE_NAMES[p["climate"]], season_name=SEASON_NAMES[p["season"]])

    def back(cid, f):
        """Адрес страницы погоды с теми же условиями и выбранным днём — куда вернуться после кнопки."""
        p = params(f, a.get_campaign(cid))
        return url_for("gen_weather", cid=cid, day=p["day"], **p["args"])

    @app.route("/campaign/<int:cid>/generators/weather/tell", methods=["POST"])
    @a.admin_required
    def gen_weather_tell(cid):
        """Строка «Погода: …» в лог кампании: всем (с уведомлением игрокам) или только Мастеру. Текст — как его поправил Мастер."""
        a.get_campaign(cid)
        f = request.form
        text = K.line(f, "text", 300)
        if not text:
            flash("Впишите, какая сегодня погода, — пустую строку в лог не пишем.", "error")
            return redirect(back(cid, f))
        everyone = f.get("to") == "all"
        line = "🌦 Погода: " + G.lower1(text)
        a.log_event(cid, line, kind="info", gm_only=not everyone)
        if everyone:
            a.notify_campaign(cid, line, url_for("party", cid=cid))
            p = params(f, a.get_campaign(cid))
            w = forecast(p["climate"], p["season"], p["day"], p["rolls"], p["again"], p["seed"], a.campaign_rules(cid)["nums"])[-1]
            snow = w["field"] and w["field"]["k"] in ("snow", "blizzard")
            a.sky_put(cid, w["field"], f"{JR.sky_word(w)}, {w['t_text']}", "u-frozen" if snow else JR.SKY_ICON[w["kind"]])       # сутки на телевизоре (sky.py)
        a.get_db().commit()
        flash("Погода объявлена: строка в логе, уведомление игрокам, на телевизоре она сутки." if everyone else "Погода записана в лог — эту строку видите только вы.", "ok")
        return redirect(back(cid, f))

    @app.route("/campaign/<int:cid>/generators/weather/field", methods=["POST"])
    @a.admin_required
    def gen_weather_field(cid):
        """«Поставить на поле»: вид погоды, сила и сильный ветер — полю этой кампании (как в окне погоды на поле)."""
        a.get_campaign(cid)
        f, db = request.form, a.get_db()
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field'", (f.get("field", type=int), cid)).fetchone()
        if m is None:
            flash("Выберите поле этой кампании.", "error")
            return redirect(back(cid, f))
        if f.get("w_kind", "") not in VW.KINDS:          # свои имена полей: «wind» в этой же форме — бросок ветра
            abort(400)
        w = VW.clean({"k": f.get("w_kind", ""), "p": f.get("w_power", type=int), "wind": f.get("w_wind") == "1"})
        changed = a.vtt_set_weather(m, w)
        db.commit()
        title = VW.title_of(w).lower()
        flash(f"На поле «{m['title']}» теперь {title}." if changed else f"На поле «{m['title']}» и так {title}.", "ok")
        return redirect(back(cid, f))
