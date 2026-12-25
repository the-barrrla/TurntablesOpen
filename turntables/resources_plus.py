"""Ресурсы с выбором: отдых с выбором (1.21) и волна дикой магии (1.22).

- В окне короткого отдыха у волшебника — «Магическое восстановление», у друида Круга Земли — «Естественное
  восстановление»: отметить потраченные ячейки суммой до половины уровня (вверх), не выше 5 круга, раз за день.
- «Источник магии» чародея: «Сделать ячейку 2 круга за 3 единицы» или «Разобрать ячейку на единицы» — бонусным действием.
- Чародей дикой магии накладывает заклинание 1+ круга — у Мастера «Попросить к20 на волну?»; на 1 — к100 и строка
  таблицы (своими словами), показать всем или только Мастеру. «Поток хаоса» — преимущество, после него у Мастера
  «Волна сработает в следующий раз». С 14 уровня («Контролируемый хаос») — два к100, игрок выбирает строку.
  «Подчинение удачи» (6 уровень) из листа: ±1к4 к любому броску за реакцию и 2 единицы чародейства (по атаке врага
  по герою сайт сам спрашивает в окне реакций — turntables/reactions.py). «Разрушительные заклинания» (18 уровень) —
  в окне действия: ещё одна кость урона заклинания, раз в ход.
- Варвар Пути дикой магии впадает в ярость — у игрока окно «Всплеск дикости: бросьте к8» (с 14 уровня — две кости
  и выбор, на дубле — любой эффект). Строка видна всем в логе и держится меткой до конца ярости; «Защитные огоньки»
  дают +1 к КД, «Тёмные щупальца» — окно «бросьте 1к12» на временные хиты. «Нестабильная отдача» (10 уровень) —
  реакция в окне «Использовать реакцию?» (turntables/reactions.py): новый всплеск вместо нынешнего.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import math

from flask import abort, flash, redirect, request, url_for

from turntables import marks as M
from turntables import multiclass as MC
from turntables.rest_day import slots_back

SCHEMA = """
CREATE TABLE IF NOT EXISTS wild_surges (         -- волна дикой магии: к20, на 1 — к100 и строка таблицы
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    stage       TEXT NOT NULL DEFAULT 'ask',       -- ask | d20 | d100 | dice | shown | done | skipped; варвар: d8 | pick | dice | done
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
"""
FONT_COST = {1: 2, 2: 3, 3: 5, 4: 6, 5: 7}          # «Гибкое накладывание»: единицы чародейства → ячейка
# Таблица волн дикой магии: 50 строк на к100 (01–02, 03–04, … 99–00) — своими словами.
SURGE = [
    "Следующую минуту в начале каждого своего хода бросайте на эту таблицу ещё раз (это правило — пропустить).",
    "Минуту вы видите невидимых существ, если они в поле зрения.",
    "Рядом с вами на минуту появляется модрон под контролем Мастера, затем исчезает.",
    "Вы накладываете «Огненный шар» 3 круга с центром на себе.",
    "Вы накладываете «Волшебную стрелу» 5 круга.",
    "Бросьте к10: рост меняется на столько дюймов — чётное значение прибавляет, нечётное отнимает.",
    "Вы накладываете «Смятение» с центром на себе.",
    "Минуту в начале каждого вашего хода вы восстанавливаете 5 хитов.",
    "До конца следующего хода у вас вырастает длинная борода из перьев; чихнёте — перья разлетятся.",
    "Вы накладываете «Скольжение» с центром на себе.",
    "Следующее заклинание, требующее спасброска, цели проходят с помехой.",
    "Кожа становится ярко-синей; снять может «Снятие проклятия».",
    "Посреди лба открывается третий глаз: минуту — преимущество на проверки Мудрости (Восприятие), связанные со зрением.",
    "Минуту все ваши заклинания с временем «1 действие» накладываются бонусным действием.",
    "Вы телепортируетесь на 60 футов в свободное место, которое видите.",
    "Вас переносит на Астральный план до конца следующего хода, потом возвращаетесь на прежнее место или рядом.",
    "Следующее заклинание с уроном в течение минуты наносит наибольший урон.",
    "Бросьте к10: возраст меняется на столько лет — чётное молодит, нечётное старит (не моложе 1 года).",
    "В свободном месте рядом появляются 1к6 летучих флумфов под контролем Мастера — они напуганы вами и исчезают через минуту.",
    "Вы восстанавливаете 2к10 хитов.",
    "Вы превращаетесь в горшок с цветком до начала следующего хода: недееспособны, уязвимы ко всему урону; на 0 хитов горшок разбивается, и вы возвращаетесь.",
    "Минуту можете бонусным действием телепортироваться на 20 футов в видимое свободное место.",
    "Вы накладываете «Левитацию» на себя.",
    "В 5 футах от вас появляется единорог под контролем Мастера и исчезает через минуту.",
    "Минуту вы не можете говорить; когда пытаетесь, изо рта вылетают розовые пузыри.",
    "Минуту перед вами парит призрачный щит: +2 к КД, иммунитет к «Волшебной стреле».",
    "Пять дней вы не пьянеете от алкоголя.",
    "Волосы выпадают и отрастают за сутки.",
    "Минуту всё горючее, чего вы касаетесь, кроме того, что надето и в руках, загорается.",
    "Вы восстанавливаете самую маленькую потраченную ячейку.",
    "Минуту вы не говорите, а кричите.",
    "Вы накладываете «Туманное облако» с центром на себе.",
    "До трёх существ на ваш выбор в 30 футах получают по 4к10 урона электричеством.",
    "Минуту вы испуганы ближайшим существом.",
    "Все существа в 30 футах становятся невидимыми на минуту; невидимость пропадает у атакующего или колдующего.",
    "Минуту вы получаете сопротивление всем видам урона.",
    "Случайное существо в 60 футах отравлено на 1к4 часа.",
    "Минуту вы светитесь ярким светом в радиусе 30 футов; существо, заканчивающее ход в 5 футах от вас, ослеплено до конца следующего хода.",
    "Вы накладываете «Превращение» на себя; провалите спасбросок — станете овцой на время заклинания.",
    "Минуту над головой у вас порхают иллюзорные бабочки и лепестки цветов.",
    "Вы можете немедленно совершить ещё один ход.",
    "Каждое существо в 30 футах получает 1к10 некротического урона; вы восстанавливаете столько же хитов, сколько всего нанесено.",
    "Вы накладываете «Отражения».",
    "Вы накладываете «Полёт» на случайное существо в 60 футах.",
    "Вы становитесь невидимым на минуту; невидимость пропадает, когда вы атакуете или колдуете.",
    "Если в течение минуты вы умрёте, сразу оживёте, как от «Реинкарнации».",
    "Минуту ваш размер увеличивается на одну категорию.",
    "Минуту вы и все существа в 30 футах уязвимы к колющему урону.",
    "Минуту вас окружает тихая неземная музыка.",
    "Вы восстанавливаете все потраченные единицы чародейства.",
]


# строки, которые сайт применяет сам (1.22): номер строки 1–50 → что сделать с чародеем
SURGE_FX = {
    8: ("mark", "Волна: в начале каждого своего хода — 5 хитов, минуту"),
    20: ("heal", "2к10"),
    21: ("cond", "incapacitated", "start"),
    30: ("slot",),
    34: ("cond", "frightened", 10),
    45: ("cond", "invisible", 10),
    50: ("sorcery",),
}


# «Всплеск дикости» варвара Пути дикой магии: к8 при каждом входе в ярость — своими словами.
# (название, что происходит, метка до конца ярости). {dc} — « Сл 13»: 8 + бонус мастерства + модификатор Телосложения.
BARB_SURGE = [
    ("Тёмные щупальца", "Вокруг вас вьются тени: существа на ваш выбор в 30 футах проходят спасбросок Телосложения{dc}, "
     "иначе получают 1к12 некротического урона. Вы получаете 1к12 временных хитов.", ""),
    ("Шаг сквозь пространство", "Вы телепортируетесь на 30 футов в свободное место, которое видите. До конца ярости это можно "
     "повторять бонусным действием в каждый свой ход.", "телепорт на 30 футов бонусным действием в каждый свой ход"),
    ("Взрывной дух", "Возле существа в 30 футах появляется призрачный флумф или пикси и в конце хода взрывается: все в 5 футах "
     "от него проходят спасбросок Ловкости{dc}, иначе получают 1к6 урона силовым полем. До конца ярости — новый дух бонусным "
     "действием в каждый свой ход.", "взрывной дух бонусным действием в каждый свой ход: ЛОВ{dc}, 1к6 силовым полем"),
    ("Оружие из магии", "До конца ярости оружие в вашей руке — лёгкое и метательное (20/60) и бьёт силовым полем; брошенное, "
     "оно возвращается в руку в конце хода.", "оружие лёгкое и метательное (20/60), урон силовым полем, возвращается в руку"),
    ("Ответный выплеск", "До конца ярости каждый, кто попадает по вам атакой, получает 1к6 урона силовым полем.",
     "попавший по вам атакой получает 1к6 урона силовым полем"),
    ("Защитные огоньки", "До конца ярости вас окружают разноцветные огоньки: +1 к КД вам и союзникам в 10 футах от вас.",
     "+1 к КД вам и союзникам в 10 футах"),
    ("Цветы и лозы", "До конца ярости земля в 15 футах от вас зарастает цветами и лозами: для врагов это труднопроходимая местность.",
     "земля в 15 футах — труднопроходимая местность для врагов"),
    ("Луч света", "Из груди бьёт луч: существо в 30 футах проходит спасбросок Телосложения{dc}, иначе получает 1к6 урона "
     "излучением и слепнет до начала вашего следующего хода. До конца ярости это можно повторять бонусным действием в каждый свой ход.",
     "луч света бонусным действием в каждый свой ход: ТЕЛ{dc}, 1к6 излучением и слепота"),
]
BARB_AC = "wild-lights"                 # ключ эффекта КД «Защитных огоньков» (turntables/ac_effects.py)


def is_wild_barb(calc):
    """Варвар Пути дикой магии с «Всплеском дикости» (3 уровень)."""
    return MC.sub_lv(calc, "barbarian", "wild_magic", "Всплеск дикости") >= 3


def barb_row(n, dc=None):
    """Строка всплеска по к8: (название, текст, метка); dc — Сл спасброска, None — без числа (таблица у Мастера)."""
    title, text, mark = BARB_SURGE[max(1, min(8, int(n))) - 1]
    s = f" Сл {dc}" if dc else ""
    return title, text.format(dc=s), mark.format(dc=s)


def barb_clear(st):
    """Снять нынешний всплеск: метку и +1 к КД «Защитных огоньков» (конец ярости или новый всплеск)."""
    st["marks"] = [m for m in st.get("marks") or [] if m.get("sp") != "wild-surge"]
    st["ac_effects"] = [e for e in st.get("ac_effects") or [] if e.get("key") != BARB_AC]


def surge_row(d100):
    """Строка таблицы по к100 (1–100): 1–2 → первая строка, … 99–100 → пятидесятая."""
    d = max(1, min(100, int(d100)))
    return (d + 1) // 2, SURGE[(d - 1) // 2]


def recoveries(calc):
    """[(«Магическое» | «Естественное» восстановление, ключ ресурса, сумма кругов)] — у мультикласса могут быть оба."""
    out = []
    wizard, land = MC.lv(calc, "wizard", "Магическое восстановление"), MC.sub_lv(calc, "druid", "land", "Естественное восстановление")
    if wizard:
        out.append(("Магическое восстановление", "arcane_recovery", MC.num(calc, "wizard", "Магическое восстановление", "sum")))
    if land >= 2:
        out.append(("Естественное восстановление", "natural_recovery", MC.num(calc, "druid", "Естественное восстановление", "sum", "land")))
    return out


def check_recovery(levels, limit, spent):
    """Можно ли вернуть эти ячейки: сумма ≤ предела, не выше 5 круга, и они потрачены. Возвращает текст ошибки или ''."""
    if not levels:
        return "Отметьте ячейки."
    if any(l > 5 for l in levels):
        return "Ячейки 6 круга и выше так не возвращаются."
    if sum(levels) > limit:
        return f"Сумма кругов {sum(levels)}, а можно не больше {limit}."
    need = {}
    for l in levels:
        need[l] = need.get(l, 0) + 1
    for l, n in need.items():
        if spent.get(l, 0) < n:
            return f"Потраченных ячеек {l} круга: {spent.get(l, 0)}."
    return ""


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["recoveries"] = recoveries

    def recovery_left(rid, ch, st, ctx):
        """Сцена «Привал»: что предложить волшебнику и друиду Круга Земли — {"name", "res", "limit", "slots": [[круг, потрачено]], "url"} или None.
        У волшебника-друида два восстановления: второе предлагается, когда первое использовано."""
        for name, key, limit in recoveries(ch["calc"]):
            if next((r["cur"] for r in st["resources"] if r.get("key") == key), 1) < 1:
                continue                    # сегодня уже возвращали
            slots = [[i + 1, min(n, st["slots_used"].get(str(i + 1), 0))] for i, n in enumerate(ctx.slots or []) if i < min(5, limit)]
            slots = [x for x in slots if x[1] > 0]
            if slots:
                return {"name": name, "res": key, "limit": limit, "slots": slots, "url": url_for("rest_recover", rid=rid, chid=ch["id"])}
        return None

    a.rest_recovery = recovery_left

    def spent_slots(ch, st):
        tv = a.tracker_view(ch, st=st)
        return {x["level"]: x["used"] for x in tv["slots"] if x["used"]}

    @app.route("/rest/<int:rid>/<int:chid>/recover", methods=["POST"])
    @a.login_required
    def rest_recover(rid, chid):
        """Короткий отдых: «Магическое» или «Естественное» восстановление — выбранные ячейки возвращаются.
        Из окна отдыха — slot по одному; из сцены «Привал» (static/fx-table.js) — slots «1,2» и ответ JSON."""
        rest, entry, ch = a.rest_entry(rid, chid)
        scene = request.headers.get("X-Requested-With") == "fetch" and request.form.get("from") == "scene"
        if rest["status"] != "open":
            if scene:
                return {"ok": False, "closed": True, "error": "Отдых уже завершён."}
            abort(409)
        rows = recoveries(ch["calc"])
        rl = next((r for r in rows if r[1] == request.form.get("res")), None) or next(iter(rows), None)
        if not rl:
            abort(404)
        name, key, limit = rl
        snap = a.Snapshot().char(chid).row("rest_dice", entry["id"])
        st = a.load_char_state(chid)
        levels = [int(x) for x in request.form.getlist("slot") + request.form.get("slots", "").split(",") if x.isdigit()]
        err = check_recovery(levels, limit, spent_slots(ch, st))
        if not err:
            spent, err2 = a.spend_resource(st, a.char_ctx(ch), key, 1)
            err = err2 or ""
        if err:
            if scene:
                return {"ok": False, "error": err}
            flash(err, "error")
            return redirect(url_for("rest_dice", rid=rid, chid=chid))
        for l in levels:
            st["slots_used"][str(l)] = max(0, st["slots_used"].get(str(l), 0) - 1)
            st["slots_pick"].pop(str(l), None)
        a.save_char_state(chid, st)
        back = slots_back(levels)          # итог привала: строка «Вернулось» у самого игрока
        get_db().execute("UPDATE rest_dice SET back = ? WHERE id = ?", (json.dumps(back + json.loads(entry["back"] or "[]"), ensure_ascii=False), entry["id"]))
        a.log_event(ch["campaign_id"], f"{ch['name']}: {name} вернуло ячейки " + ", ".join(f"{l} круга" for l in sorted(levels)),
                    kind="rest", undo=snap.dump(), private_to=ch["owner_id"])
        a.bump(ch["campaign_id"])
        get_db().commit()
        if scene:
            more = recovery_left(rid, ch, a.load_char_state(chid), a.char_ctx(ch))
            return {"ok": True, "back": back, **({"rec": more} if more else {})}
        flash(f"{name}: ячейки возвращены.", "ok")
        return redirect(url_for("rest_dice", rid=rid, chid=chid))

    @app.route("/character/<int:chid>/font", methods=["POST"])
    @a.login_required
    def sorcery_font(chid):
        """«Источник магии»: ячейка за единицы чародейства или единицы из ячейки (бонусным действием в бою)."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch) or MC.lv(ch["calc"], "sorcerer", "Источник магии") < 2:
            abort(403)
        fail = form_fail(chid)
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        ctx = a.char_ctx(ch)
        lvl = request.form.get("level", type=int) or 0
        cid = ch["campaign_id"]
        cb, row = a.combat_row_of(cid, f"pc:{chid}")
        if row and json.loads(row["econ"] or "{}").get("bonus"):
            return fail("Бонусное действие в этот ход уже потрачено.")
        if request.form.get("action") == "make":
            if lvl not in FONT_COST:
                abort(400)
            spent, err = a.spend_resource(st, ctx, "sorcery", FONT_COST[lvl])
            if err:
                return fail(err)
            st.setdefault("bonus_slots", {})
            if st["slots_used"].get(str(lvl), 0) > 0:
                st["slots_used"][str(lvl)] -= 1
            else:
                st["bonus_slots"][str(lvl)] = st["bonus_slots"].get(str(lvl), 0) + 1      # сверх обычных — до долгого отдыха
            text = f"{ch['name']} создаёт ячейку {lvl} круга за {FONT_COST[lvl]} единицы чародейства (Источник магии)"
        else:
            free = next((x for x in a.tracker_view(ch, st=st)["slots"] if x["level"] == lvl and x["max"] > x["used"]), None)
            if not free:
                return fail(f"Свободной ячейки {lvl} круга нет.")
            r = next((x for x in st["resources"] if x.get("key") == "sorcery"), None)
            if r is None:
                p = next((x for x in ctx.presets if x[0] == "sorcery"), None)
                r = {"key": "sorcery", "name": p[1], "max": p[2], "cur": p[2], "reset": p[3]}
                st["resources"].append(r)
            if r["cur"] + lvl > r["max"]:
                return fail(f"Единиц чародейства станет больше максимума ({r['max']}).")
            if st.get("bonus_slots", {}).get(str(lvl)):
                st["bonus_slots"][str(lvl)] -= 1
            else:
                st["slots_used"][str(lvl)] = st["slots_used"].get(str(lvl), 0) + 1
            r["cur"] += lvl
            text = f"{ch['name']} разбирает ячейку {lvl} круга на {lvl} единиц чародейства (Источник магии)"
        if row:
            econ = json.loads(row["econ"] or "{}")
            econ["bonus"] = True
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
            text += ", бонусным действием"
        a.save_char_state(chid, st)
        a.log_event(cid, text, kind="action", undo=snap.dump())
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "text": text}
        said = text.removeprefix(ch["name"] + " ")
        flash(said[:1].upper() + said[1:] + ".", "ok")
        return done_redirect(chid)

    def form_fail(chid):
        """Ошибка умения: fetch (панель хода) — JSON 409; обычная форма (окно «Действие») — сообщение и назад в то же окно
        на то же умение (err_next)."""
        def fail(msg):
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": False, "error": msg}, 409
            flash(msg, "error")
            back = request.form.get("err_next")
            return redirect(a.safe_next(back) if back else (request.referrer or url_for("character_view", cid=chid)))
        return fail

    def done_redirect(chid):
        """Умение записано из окна «Действие»: туда же, куда ведёт его «Отмена» (next), обычно «Отряд»."""
        nxt = request.form.get("next")
        return redirect(a.safe_next(nxt) if nxt else (request.referrer or url_for("character_view", cid=chid)))

    def sorc_direct(ch):
        """Данные для полей «Источника магии», «Потока хаоса» и «Подчинения удачи» в окне «Действие» (вкладка «Умение»):
        их выполняют прямо оттуда. None — не чародей 2+ уровня."""
        calc = ch["calc"] if ch else {}
        if MC.lv(calc, "sorcerer", "Источник магии") < 2:
            return None
        st = a.load_char_state(ch["id"])
        presets = a.char_ctx(ch).presets

        def res(key):
            r = next((x for x in st.get("resources") or [] if x.get("key") == key), None)
            if r:
                return r["cur"], r["max"]
            p = next((x for x in presets if x[0] == key), None)
            return (p[2], p[2]) if p else (0, 0)
        pts, pts_max = res("sorcery")
        slots = a.tracker_view(ch, st=st)["slots"]
        top = max([x["level"] for x in slots if x["max"]] + [0])        # как на панели хода: ячейки выше своих кругов не создаются
        wild = is_wild(ch)
        return {"font": url_for("sorcery_font", chid=ch["id"]), "tides": url_for("tides_of_chaos", chid=ch["id"]),
                "bend": url_for("bend_luck", chid=ch["id"]), "points": pts, "points_max": pts_max,
                "make": [(lvl, cost, pts >= cost) for lvl, cost in FONT_COST.items() if lvl <= top],
                "brk": [(x["level"], x["max"] - x["used"], pts + x["level"] <= pts_max)          # не выше максимума единиц
                        for x in slots if x["level"] <= 5 and x["max"] > x["used"]],
                "wild": wild, "tides_left": res("tides_chaos")[0] if wild else 0,
                "bend_ok": MC.sub_lv(calc, "sorcerer", "wild", "Подчинение удачи") >= 6}

    app.jinja_env.globals["sorc_direct"] = sorc_direct

    # ---------------- волна дикой магии ----------------
    def is_wild(ch):
        return MC.sub_lv(ch["calc"], "sorcerer", "wild", "Волна дикой магии") > 0

    def two_d100(ch):
        """«Контролируемый хаос» (14 уровень): по таблице волн бросают дважды и берут любую строку."""
        return bool(ch) and MC.sub_lv(ch["calc"], "sorcerer", "wild", "Контролируемый хаос") >= 14

    def on_spell(cid, ch, spell_level, sid=None):
        """После заклинания 1+ круга у чародея дикой магии: подсказка Мастеру или (после «Потока хаоса») сразу к100.
        sid — заклинание: у мультикласса волну вызывают только заклинания чародея."""
        if not is_wild(ch) or not spell_level:
            return
        sp = next((s for s in ch["calc"].get("spells") or [] if s["id"] == sid), None) if ch["calc"].get("classes") else None
        if sp and not any(MC.sub_lv(MC.part(ch["calc"], c) or {}, "sorcerer", "wild", "Волна дикой магии") for c in sp["by"] if c):
            return
        st = a.load_char_state(ch["id"])
        forced = bool(st.get("surge_next"))
        if forced:
            st.pop("surge_next", None)
            for r in st["resources"]:
                if r.get("key") == "tides_chaos":
                    r["cur"] = r["max"]          # «Поток хаоса» возвращается после волны
            a.save_char_state(ch["id"], st)
        get_db().execute("INSERT INTO wild_surges (campaign_id, character_id, stage, data, created_at) VALUES (?, ?, ?, ?, ?)",
                         (cid, ch["id"], "d100" if forced else "ask",
                          json.dumps({"forced": forced, "name": ch["name"], "two": two_d100(ch)}, ensure_ascii=False), a.now()))
        a.bump(cid)

    a.wild_on_spell = on_spell

    def bombard_of(cid, akey):
        """«Разрушительные заклинания» (18 уровень): None — умения нет; {"used"} — было ли уже в этот ход (в бою)."""
        if not akey.startswith("pc:") or not akey[3:].isdigit():
            return None
        ch = a.get_character(int(akey[3:]))
        if not ch or MC.sub_lv(ch["calc"], "sorcerer", "wild", "Разрушительные заклинания") < 18:
            return None
        cb, row = a.combat_row_of(cid, akey)
        return {"used": bool(cb and row and json.loads(row["econ"] or "{}").get("bombard") == a.combat_turn_key(cb))}

    app.jinja_env.globals["spell_bombard_of"] = bombard_of

    def bombard_apply(cid, akey, gm_notes):
        """Записано действие с «Разрушительными заклинаниями»: кость урона уже в строке урона, здесь — «было в этот ход»."""
        b = bombard_of(cid, akey)
        if b is None:
            return []
        if b["used"]:
            gm_notes.append("«Разрушительные заклинания» уже были в этот ход — проверьте урон.")
            return []
        cb, row = a.combat_row_of(cid, akey)
        if row:
            db = get_db()
            econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"] or "{}")
            econ["bombard"] = a.combat_turn_key(cb)
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        return ["Разрушительные заклинания"]

    a.spell_bombard = bombard_apply

    def surge_apply(cid, ch, n, notes):
        """Строка волны сама меняет то, что сайт может: ячейку, единицы чародейства, состояние, метку (1.22).
        Возвращает, что сделано («вернулась ячейка 1 круга»), или ''."""
        eff = SURGE_FX.get(n)
        if not eff or eff[0] == "heal":
            return ""
        st, ctx = a.load_char_state(ch["id"]), a.char_ctx(ch)
        done = ""
        if eff[0] == "slot":
            spent = [x["level"] for x in a.tracker_view(ch, st=st)["slots"] if x["used"] > 0]
            if spent:
                lvl = min(spent)
                st["slots_used"][str(lvl)] = max(0, st["slots_used"].get(str(lvl), 0) - 1)
                st["slots_pick"].pop(str(lvl), None)
                done = f"вернулась ячейка {lvl} круга"
            else:
                done = "потраченных ячеек нет — возвращать нечего"
        elif eff[0] == "sorcery":
            r = next((x for x in st["resources"] if x.get("key") == "sorcery"), None)
            if r is not None and r["cur"] < r["max"]:
                done = f"единицы чародейства: {r['cur']} → {r['max']}"
                r["cur"] = r["max"]
            else:
                done = "единицы чародейства и так полные"
        elif eff[0] == "cond":
            _, row = a.combat_row_of(cid, f"pc:{ch['id']}")
            if eff[2] == "start":
                until, rounds = ({"who": f"cb:{row['id']}", "when": "start", "skip": 0, "label": "до начала его следующего хода"}, None) if row else (None, 1)
            else:
                until, rounds = None, eff[2]
            a.tracker.add_condition(st, ctx, eff[1], rounds, until, notes)
            done = "состояние «" + a.dnd_data.CONDITIONS_BY_ID[eff[1]]["name"].lower() + "»" + (" на минуту" if rounds == 10 else "")
        elif eff[0] == "mark":
            M.add(st, "other", eff[1], src=f"pc:{ch['id']}", rounds=10)
            done = "метка на минуту: 5 хитов в начале хода"
        a.save_char_state(ch["id"], st)
        return done

    def surge_d100(cid, r, d, v):
        """Строка волны по к100 = v: записать, применить то, что сайт может; вернуть стадию — shown или dice (хиты по костям)."""
        n, text = surge_row(v)
        d.update(d100=v, row=text, n=n)
        rolls = d.get("rolls") or []
        head = f"🌀 {r['hero']}: волна дикой магии, к100 = " + (f"{rolls[0]} и {rolls[1]}, выбрано {v}" if len(rolls) == 2 else str(v))
        eff = SURGE_FX.get(n)
        if eff and eff[0] == "heal":         # хиты по костям — окно игроку «Бросьте 2к10»
            d["dice"] = eff[1]
            a.log_event(cid, f"{head}: {text} Ждём {eff[1]}.", kind="action", gm_only=True)
            return "dice"
        ch = a.get_character(r["character_id"])
        snap, notes = a.Snapshot().char(ch["id"]), []
        done = surge_apply(cid, ch, n, notes)
        if done:
            d["applied"] = done
        a.log_event(cid, [f"{head}: {text}" + (f" Применено: {done}." if done else "")] + notes,
                    kind="action", gm_only=True, undo=snap.dump() if done else None)
        return "shown"

    def open_surges(cid):
        rows = get_db().execute("SELECT * FROM wild_surges WHERE campaign_id = ? AND stage IN ('ask', 'd20', 'd100', 'dice', 'shown', 'd8', 'pick')"
                                " ORDER BY id", (cid,)).fetchall()
        out = []
        for r in rows:
            d = json.loads(r["data"] or "{}")
            out.append(dict(d, id=r["id"], stage=r["stage"], url=url_for("wild_surge", sid=r["id"])))
        return out

    app.jinja_env.globals["wild_surges_open"] = lambda cid: open_surges(cid) if a.is_admin() else []
    app.jinja_env.globals["surge_next_of"] = lambda cid: [ch["name"] for ch in a.load_characters("c.campaign_id = ?", (cid,))
                                                          if is_wild(ch) and a.load_char_state(ch["id"]).get("surge_next")] if a.is_admin() else []

    def live_for(uid):
        out = []
        for r in get_db().execute("SELECT w.*, ch.owner_id FROM wild_surges w JOIN characters ch ON ch.id = w.character_id"
                                  " WHERE ch.owner_id = ? AND w.stage IN ('d20', 'd100', 'dice', 'd8', 'pick')", (uid,)):
            d = json.loads(r["data"] or "{}")
            out.append({"key": f"ws-{r['id']}-{r['stage']}", "type": "wild", "stage": r["stage"], "name": d.get("name", ""),
                        "url": url_for("wild_surge", sid=r["id"]), "dice": d.get("dice"), "row": d.get("row") if r["stage"] == "dice" else None,
                        "kind": d.get("kind", ""), "two": bool(d.get("two")), "why": d.get("why", ""),
                        "rolls": d.get("rolls"), "choices": d.get("choices") if r["stage"] == "pick" else None})
        return out

    a.wild_live = live_for

    # ---------------- всплеск дикости варвара ----------------
    def barb_dc(calc):
        con = next((x["score"] for x in calc.get("abilities") or [] if x["id"] == "con"), 10)
        return 8 + calc.get("prof_n", 2) + a.dnd_data.mod(con)

    def barb_cancel(chid):
        """Ярость кончилась или начался новый всплеск — недобро́шенный к8 больше не нужен."""
        get_db().execute("UPDATE wild_surges SET stage = 'skipped' WHERE character_id = ? AND stage IN ('d8', 'pick')"
                         " AND json_extract(data, '$.kind') = 'barb'", (chid,))

    def barb_start(cid, ch, why="rage"):
        """Впал в ярость (или «Нестабильная отдача») — окно игроку «Всплеск дикости: бросьте к8», с 14 уровня — две к8."""
        if not is_wild_barb(ch["calc"]):
            return None
        barb_cancel(ch["id"])
        data = {"kind": "barb", "name": ch["name"], "why": why, "two": MC.sub_lv(ch["calc"], "barbarian", "wild_magic", "Контролируемый всплеск") >= 14}
        sid = get_db().execute("INSERT INTO wild_surges (campaign_id, character_id, stage, data, created_at) VALUES (?, ?, 'd8', ?, ?)",
                               (cid, ch["id"], json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        a.bump(cid)
        return sid

    a.barb_on_rage, a.barb_cancel, a.barb_clear = barb_start, barb_cancel, barb_clear

    def barb_apply(cid, ch, n, d):
        """Эффект всплеска n (1–8): метка до конца ярости, у «Огоньков» — +1 к КД, у «Щупалец» — окно «бросьте 1к12».
        Новый всплеск заменяет прежний. Возвращает следующую стадию."""
        title, text, mark = barb_row(n, barb_dc(ch["calc"]))
        d.update(n=n, title=title, row=text)
        snap, st = a.Snapshot().char(ch["id"]), a.load_char_state(ch["id"])
        barb_clear(st)
        rage = next((m for m in st["marks"] if m["k"] == "rage"), None)
        if mark and rage:            # метка того же вида, что у ярости, — снимается вместе с ней
            M.add(st, "rage", f"Всплеск дикости: {mark}", src=f"pc:{ch['id']}", sp="wild-surge", rounds=rage.get("rounds"), same=False)
            if n == 6:
                a.ac_effects.add(st, BARB_AC, rounds=rage.get("rounds") or 10, source=f"pc:{ch['id']}")
                d["applied"] = "+1 к КД до конца ярости"
        a.save_char_state(ch["id"], st)
        rolls = d.get("rolls")
        head = f"🌀 {ch['name']}: всплеск дикости, к8 = " + (f"{rolls[0]} и {rolls[1]}, выбран {n}" if rolls else str(n))
        if n == 1:
            d["dice"] = "1к12"
        a.log_event(cid, f"{head} — {title}. {text}" + (" Ждём 1к12 на временные хиты." if n == 1 else ""), kind="action", undo=snap.dump())
        return "dice" if n == 1 else "done"

    def barb_raging(chid):
        return bool(a.load_char_state(chid).get("toggles", {}).get("rage"))

    @app.route("/wild/<int:sid>", methods=["POST"])
    @a.login_required
    def wild_surge(sid):
        """Мастер: «Попросить к20» / «Не нужно» / «Показать всем»; игрок (или Мастер): вписать к20 или к100."""
        db = get_db()
        r = db.execute("SELECT w.*, ch.owner_id, ch.name AS hero FROM wild_surges w JOIN characters ch ON ch.id = w.character_id WHERE w.id = ?",
                       (sid,)).fetchone()
        if r is None:
            abort(404)
        if not (a.is_admin() or r["owner_id"] == a.current_user()["id"]):
            abort(403)
        d = json.loads(r["data"] or "{}")
        act = request.form.get("action", "roll")
        cid = r["campaign_id"]
        stage = r["stage"]
        barb = d.get("kind") == "barb"
        if barb and act == "roll" and stage == "d8":        # всплеск дикости варвара: к8, с 14 уровня — две
            vals = []
            for k in ("value", "value2") if d.get("two") else ("value",):
                try:
                    v = int(request.form.get(k, ""))
                except ValueError:
                    return {"ok": False, "error": "Впишите, что выпало" + (" на обеих к8." if d.get("two") else " на к8.")}, 400
                if not 1 <= v <= 8:
                    return {"ok": False, "error": "На к8 выпадает от 1 до 8."}, 400
                vals.append(v)
            if not barb_raging(r["character_id"]):
                stage = "skipped"            # ярость уже кончилась (отменили или вышло время) — всплеска нет
            elif len(vals) == 2:             # «Контролируемый всплеск»: один из двух эффектов, на дубле — любой
                ch = a.get_character(r["character_id"])
                opts = list(range(1, 9)) if vals[0] == vals[1] else sorted(set(vals))
                dc = barb_dc(ch["calc"])
                d.update(rolls=vals, opts=opts, choices=[dict(zip(("n", "title", "text"), (n,) + barb_row(n, dc)[:2])) for n in opts])
                stage = "pick"
                a.log_event(cid, f"{r['hero']}: всплеск дикости, к8 = {vals[0]} и {vals[1]} — "
                                 + ("дубль, можно выбрать любой эффект" if vals[0] == vals[1] else "выбирает один из двух"), kind="check", gm_only=True)
            else:
                stage = barb_apply(cid, a.get_character(r["character_id"]), vals[0], d)
        elif barb and act == "pick" and stage == "pick":
            try:
                n = int(request.form.get("value", ""))
            except ValueError:
                abort(400)
            if n not in d.get("opts", []):
                return {"ok": False, "error": "Такого эффекта на выбор нет."}, 400
            stage = barb_apply(cid, a.get_character(r["character_id"]), n, d) if barb_raging(r["character_id"]) else "skipped"
        elif barb and act == "roll" and stage == "dice":    # «Тёмные щупальца»: 1к12 временных хитов
            try:
                v = int(request.form.get("value", ""))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало."}, 400
            if not 1 <= v <= 12:
                return {"ok": False, "error": "На к12 выпадает от 1 до 12."}, 400
            snap, st = a.Snapshot().char(r["character_id"]), a.load_char_state(r["character_id"])
            st["temp"] = max(st.get("temp") or 0, v)
            a.save_char_state(r["character_id"], st)
            d.update(rolled=v, applied=f"временные хиты {st['temp']} (1к12 = {v})")
            stage = "done"
            a.log_event(cid, f"🌀 {r['hero']}: всплеск дикости — {d['applied']}", kind="action", undo=snap.dump())
        elif barb and (act != "skip" or not a.is_admin()):     # у всплеска нет «Попросить к20» и «Показать всем»
            abort(400)
        elif act == "ask" and a.is_admin():
            stage = "d20"
            a.log_event(cid, f"{r['hero']}: Мастер просит к20 на волну дикой магии", kind="check", gm_only=True)
        elif act == "skip" and a.is_admin():
            stage = "skipped"
        elif act == "pick" and stage == "pick":           # «Контролируемый хаос»: одна из двух строк волны
            try:
                v = int(request.form.get("value", ""))
            except ValueError:
                abort(400)
            if v not in d.get("opts", []):
                return {"ok": False, "error": "Такой строки на выбор нет."}, 400
            stage = surge_d100(cid, r, d, v)
        elif act == "show" and a.is_admin() and stage == "shown":
            stage = "done"
            a.log_event(cid, f"🌀 Волна дикой магии ({r['hero']}): {d.get('row')}" + (f" ({d['applied']})" if d.get("applied") else ""), kind="action")
        elif act == "hide" and a.is_admin() and stage == "shown":
            stage = "done"
        elif act == "roll" and stage in ("d20", "d100", "dice"):
            try:
                v = int(request.form.get("value", ""))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало."}, 400
            if stage == "dice":          # «Вы восстанавливаете 2к10 хитов»: сумма костей — хиты чародею (1.22)
                if not 2 <= v <= 20:
                    return {"ok": False, "error": "На 2к10 выпадает от 2 до 20."}, 400
                ch = a.get_character(r["character_id"])
                snap = a.Snapshot().char(ch["id"])
                st, notes = a.load_char_state(ch["id"]), []
                a.tracker.heal(st, a.char_ctx(ch), v, notes)
                a.injury_magic(cid, st, a.char_ctx(ch), 0, "", notes)         # магическое лечение снимает излечимые травмы
                a.save_char_state(ch["id"], st)
                d.update(rolled=v, applied=f"восстановлено {v} хитов (2к10)")
                stage = "shown"
                a.log_event(cid, [f"🌀 {r['hero']}: волна дикой магии — {d['applied']}"] + notes, kind="action", gm_only=True, undo=snap.dump())
            elif stage == "d20":
                if not 1 <= v <= 20:
                    return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
                d["d20"] = v
                d["two"] = two_d100(a.get_character(r["character_id"]))
                stage = "d100" if v == 1 else "done"
                a.log_event(cid, f"{r['hero']}: к20 на волну = {v}" + (", волна! Теперь к100" if v == 1 else ", волны нет"), kind="check", gm_only=True)
            else:
                vals = [v]
                if d.get("two"):             # «Контролируемый хаос»: второй к100
                    try:
                        vals.append(int(request.form.get("value2", "")))
                    except ValueError:
                        return {"ok": False, "error": "Впишите, что выпало на обоих к100."}, 400
                if any(not 1 <= x <= 100 for x in vals):
                    return {"ok": False, "error": "Впишите число от 1 до 100" + (" на обоих к100." if len(vals) == 2 else ".")}, 400
                if len(vals) == 2:
                    d["rolls"] = vals
                if len(vals) == 2 and surge_row(vals[0])[0] != surge_row(vals[1])[0]:
                    d.update(opts=vals, choices=[{"n": x, "title": "", "text": surge_row(x)[1]} for x in vals])
                    stage = "pick"
                    a.log_event(cid, f"{r['hero']}: волна дикой магии, к100 = {vals[0]} и {vals[1]} — контролируемый хаос, выбирает строку",
                                kind="check", gm_only=True)
                else:                        # один к100 или оба на одну строку
                    stage = surge_d100(cid, r, d, vals[0])
        else:
            abort(400)
        db.execute("UPDATE wild_surges SET stage = ?, data = ? WHERE id = ?", (stage, json.dumps(d, ensure_ascii=False), sid))
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    @app.route("/character/<int:chid>/bend", methods=["POST"])
    @a.login_required
    def bend_luck(chid):
        """«Подчинение удачи» из листа: ±1к4 к чужому броску (спасбросок, проверка, атака союзника) — реакция и
        2 единицы чародейства; итог броска Мастер поправляет сам, в логе видно, на сколько."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch) or MC.sub_lv(ch["calc"], "sorcerer", "wild", "Подчинение удачи") < 6:
            abort(403)
        fetch = request.headers.get("X-Requested-With") == "fetch"

        fail = form_fail(chid)
        try:
            d4 = int(request.form.get("d4", ""))
        except ValueError:
            return fail("Впишите, что выпало на к4.")
        if not 1 <= d4 <= 4:
            return fail("На к4 выпадает от 1 до 4.")
        sign = "+" if request.form.get("sign") == "+" else "−"
        who = " ".join((request.form.get("who") or "").split())[:40]
        cid = ch["campaign_id"]
        cb, row = a.combat_row_of(cid, f"pc:{chid}")
        econ = json.loads(row["econ"] or "{}") if row else {}
        if econ.get("reaction"):
            return fail("Реакция в этом раунде уже потрачена.")
        ban = a.reaction_ban(f"pc:{chid}")
        if ban:
            return fail(f"Реакций сейчас нет: {ban}.")
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        spent, err = a.spend_resource(st, a.char_ctx(ch), "sorcery", 2)
        if err:
            return fail(err)
        a.save_char_state(chid, st)
        if row:
            econ["reaction"] = True
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        a.log_event(cid, f"{ch['name']}: Подчинение удачи — {sign}{d4} к броску" + (f" ({who})" if who else "") + f", реакция ({spent})",
                    kind="action", undo=snap.dump())
        get_db().commit()
        if fetch:
            return {"ok": True}
        flash(f"Подчинение удачи: {sign}{d4} к броску" + (f" ({who})" if who else "") + ". Мастер увидит это в логе.", "ok")
        return done_redirect(chid)

    @app.route("/character/<int:chid>/tides", methods=["POST"])
    @a.login_required
    def tides_of_chaos(chid):
        """«Поток хаоса»: преимущество на один бросок; у Мастера — «Волна сработает в следующий раз»."""
        ch = a.get_character(chid)
        if not a.can_act_char(ch) or not is_wild(ch):
            abort(403)
        snap = a.Snapshot().char(chid)
        st = a.load_char_state(chid)
        spent, err = a.spend_resource(st, a.char_ctx(ch), "tides_chaos", 1)
        if err:
            return form_fail(chid)(err)
        st["surge_next"] = True
        M.add(st, "other", "Поток хаоса: преимущество на одну атаку, проверку или спасбросок", src=f"pc:{chid}", uses=1)
        a.save_char_state(chid, st)
        a.log_event(ch["campaign_id"], f"{ch['name']}: Поток хаоса, преимущество на один бросок", kind="action", undo=snap.dump())
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        flash("Поток хаоса: преимущество на один бросок. Следующая волна дикой магии сработает сама.", "ok")
        return done_redirect(chid)
