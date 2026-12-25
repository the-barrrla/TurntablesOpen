"""Просьба о реакции.

Мастер вносит атаку по герою, у которого есть подходящая реакция, — сайт на несколько секунд задерживает итог:
у игрока окно «Гоблин попал по вам (17). Использовать реакцию?» с вариантами «Щит (+5 КД — станет промахом)»,
«Невероятное уклонение (половина урона)», «Отражение снарядов», «Поглощение стихий», «Адское возмездие»,
«Нестабильная отдача» (варвар Пути дикой магии в ярости: новый всплеск дикости), «Подчинение удачи» (чародей дикой
магии с 6 уровня: −1к4 к броску атаки за 2 единицы чародейства — спрашивают и того, по кому попали, и других
чародеев дикой магии в бою) и «Нет».
Мастер в это время видит «Ждём ответа Лиры…» и кнопку «Не ждать». Враг накладывает заклинание — у тех, у кого
есть «Контрзаклинание», появляется «Контрзаклинание?». В листе — о каких реакциях спрашивать (галочки): только
те, что есть у самого героя.

Реакции подклассов описаны в данных умения — fx.react в turntables/subclasses_data.py: когда
спрашивать (попали по вам, по союзнику, крит, бросок с преимуществом или помехой, в ярости) и что сделать с броском
(помеха и переброс — Мастер вписывает второй к20 в окне атаки; крит → обычное; половина урона; урон меньше на
кость; −кость к броску; без преимущества и помехи; невидимость; урон обидчику; урон союзника — на себя).

Урон без броска атаки (заклинание по области, дыхание, ловушка) тоже спрашивает — самого героя и союзников, у которых
реакция «по союзнику»: у реакций данных — any (по книге сработает на любой урон) и dts (только эти виды), «Поглощение
стихий», «Адское возмездие» (урон нанесло существо, а не ловушка), «Нестабильная отдача», «Щит» от «Волшебной стрелы».
Спасбросок по области — окно сразу после броска героя, до «Применить» Мастера (turntables/group_saves.py); урон,
записанный сразу, — окно после него, и лишнее возвращается. Реакция у героя одна: ответил на одно окно — остальные его
окна закрываются; несколько героев могут помочь одной цели, их ответы складываются.

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import time

from flask import abort, request, url_for

from turntables import combat_rules as CR
from turntables import group_saves as GS
from turntables import hero_gifts
from turntables import marks as M
from turntables import multiclass as MC
from turntables import subclass_mech as SM

SCHEMA = """
CREATE TABLE IF NOT EXISTS reaction_asks (       -- «Использовать реакцию?»: окно у игрока, Мастер ждёт ответа
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    target      TEXT NOT NULL,
    owner_id    INTEGER,
    roll_id     INTEGER,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'wait',     -- wait | answered | skipped
    created_at  TEXT NOT NULL
);
"""
WAIT_BACK = 120            # секунд: столько можно ответить на уже нанесённый урон — Мастер этого не ждёт
WAIT = 20                  # секунд: столько окно ждёт ответа, потом итог идёт как есть
LATE = "Мастер уже записал этот удар. Реакция не потрачена."
ELEMENTS = {"acid", "cold", "fire", "lightning", "thunder"}
REACTIONS = [
    ("shield", "Щит", "+5 к КД до начала вашего хода"),
    ("uncanny", "Невероятное уклонение", "половина урона от этой атаки"),
    ("deflect", "Отражение снарядов", "урон дальнобойной атаки оружием уменьшается на 1к10 + ЛОВ + уровень монаха"),
    ("absorb", "Поглощение стихий", "сопротивление этому виду урона до начала вашего хода"),
    ("rebuke", "Адское возмездие", "после урона: {dice}к10 огнём по обидчику, спасбросок ЛОВ"),
    ("counterspell", "Контрзаклинание", "прервать заклинание врага; если оно выше круга ячейки, нужна проверка Сл 10 + круг"),
    ("backlash", "Нестабильная отдача", "новый всплеск дикости по таблице к8 вместо нынешнего"),
    ("bend", "Подчинение удачи", "−1к4 к броску атаки врага (2 единицы чародейства)"),
]
BEND_COST = 2              # «Подчинение удачи»: единиц чародейства


def bend_text(roll):
    """Подсказка к «Подчинению удачи»: с какого результата к4 атака станет промахом; None — к4 её уже не спасёт."""
    ac, total = roll.get("ac"), roll.get("total")
    if ac is None or total is None or roll.get("crit") or total >= ac + 4:
        return None
    need = total - ac + 1
    return ("−1к4 к броску атаки: " + ("станет промахом при любом результате" if need <= 1 else f"промах, если выпадет {need} или больше")
            + f" ({BEND_COST} единицы чародейства)")
MISSILE = "magic-missile"  # «Щит» спасает от неё целиком
NAMES = {k: n for k, n, _ in REACTIONS}
TEXTS = {k: t for k, _, t in REACTIONS}
SPELL_OF = {"shield": "shield", "absorb": "absorb-elements", "rebuke": "hellish-rebuke", "counterspell": "counterspell"}
LEVEL = {"shield": 1, "absorb": 1, "rebuke": 1, "counterspell": 3}      # круг заклинания
RES_LEVEL = {"infernal_rebuke": 2}                                      # «Дьявольское наследие»: сразу 2 кругом
NO_REACTION = ("ritual", "passive")                                     # этими способами реакцией не наложить


def die_max(die):
    """«2к6» → 12: наибольшее, что можно вписать."""
    n, _, f = str(die).partition("к")
    f, _, plus = f.partition("+")          # «1к10+3»: бонус мастерства уже в сумме
    return int(n or 1) * int(f or 6) + int(plus or 0)


def roll_after(roll, d):
    """Бросок атаки с к20 = d вместо прежнего: {total, hit, crit, nat1, nat20}."""
    r = CR.roll_attack(d, None, "normal", roll.get("bonus") or 0, roll.get("ac"), roll.get("crit_from") or 20, roll.get("auto"))
    return {k: r[k] for k in ("total", "hit", "crit", "nat1", "nat20")}


def fx_text(s, roll, calc=None):
    """Что сделает реакция подкласса s с этим броском — строка в окне «Использовать реакцию?»."""
    roll, e = roll or {}, s.get("effect")
    ac, total, hurt = roll.get("ac"), roll.get("total"), roll.get("inst") is not None      # hurt — урон без броска атаки
    if e == "dis":
        out = "помеха к этой атаке — из двух к20 берётся меньший"
    elif e == "reroll":
        out = "атакующий перебрасывает к20 — берётся новый"
    elif e == "uncrit":
        out = "критическое попадание станет обычным"
    elif e == "half" and s.get("dts"):
        out = "сопротивление этому урону"
    elif e == "half":
        out = f"половина этого урона: {roll['now'] // 2} вместо {roll['now']}" if hurt else "половина урона от этой атаки"
    elif e == "reduce":
        out = f"урон меньше на {s['slot']} × круг ячейки" if s.get("slot") else f"урон меньше на {s.get('flat') or s['die']}" + (" за каждую" if s.get("up") else "") + (" — столько же силовым полем атаковавшему" if s.get("back_force") and not hurt else "")
    elif e == "minus":
        need = total - ac + 1 if ac is not None and total is not None and not roll.get("crit") else None
        out = f"−{s['die']} к броску атаки" + ("" if need is None or need > die_max(s["die"]) else
                                              ": станет промахом при любом результате" if need <= 1 else f": промах, если выпадет {need} или больше")
    elif e == "cancel":
        out = "без преимущества и помехи — берётся первый к20"
        if roll.get("mode") in ("adv", "dis") and roll.get("d1"):
            r = roll_after(roll, roll["d1"])
            out += f" ({roll['d1']}): " + ("попадание" if r["hit"] else "станет промахом")
    elif e == "vanish":
        out = "невидимость до " + ("конца вашего следующего хода" if s.get("till") == "end" else "начала вашего хода")
    elif e == "back":
        dc = s.get("dc") or ((calc or {}).get("spell") or {}).get("dc")       # у реакции черты — своя Сл
        out = f"{s['dice']} {s.get('dt', '')} {'обидчику' if hurt or roll.get('saved') else 'атаковавшему'}" + (f", спасбросок {SM.ABBR[s['save']]}" + (f" Сл {dc}" if dc else "") +
                                                                                                (", при успехе половина" if s.get("half") else f"; провал — оттолкнуть {s['keep']}" if s.get("keep") else "")
                                                                                                if s.get("save") else "")
    elif e == "ac" and s.get("till"):
        out = "сделайте атаку: если её результат выше вашего КД, он заменит КД"
    elif e == "ac":
        miss = ac is not None and total is not None and not roll.get("crit") and total < ac + s["add"]
        out = f"+{s['add']} к КД против этой атаки" + (": станет промахом" if miss else "")
    elif e == "take":
        out = f"этот урон ({roll['now']}) получаете вы вместо союзника" if hurt else "урон этой атаки получаете вы вместо союзника"
    elif e == "ward":
        out = "урон сначала принимает ваша Магическая защита"
    elif e in ECHO:
        out = ("обидчик получит половину этого урона" if s.get("part") else ECHO[e]) + (f" ({roll['now']})" if hurt else "")
    elif e == "evade":
        out = s.get("what") or "урона нет: вы уже не там"
    elif e == "strike":
        out = "одна атака оружием"
    elif e == "act":
        out = s.get("say") or "откроется готовое действие"
    else:
        out = s.get("name", "")
    return out + (f"; {s['note']}" if s.get("note") else "")


def data_reacts(calc):
    """Реакции подкласса и черт из данных умений (fx.react); «Выносливость камня» голиафа узнаём по счётчику расы."""
    out = SM.specs(calc, ("react",))
    if any(r[0] == "stone_endurance" for src in (calc.get("race"), calc.get("subrace")) for r in (src or {}).get("res") or []):
        con = next(((x["score"] - 10) // 2 for x in calc["abilities"] if x["id"] == "con"), 0)
        out.append({"key": "stone_endurance", "name": "Выносливость камня", "effect": "reduce", "any": 1, "res": "stone_endurance",
                    "die": "1к12" + (f"+{con}" if con > 0 else "")})
    return out


ECHO = {"drink": "вместо урона — лечение на его половину", "gain": "получите столько же временных хитов", "mirror": "обидчик получит столько же урона", "soak": "урон уйдёт в запас"}


def reacts_of(c):
    """Реакции героя c и то, что дают метки на нём: щит из к8 «Бастион закона», который поставил чародей."""
    out = data_reacts(c["calc"])
    for m in c["st"].get("marks") or ():
        if m.get("sp") == "bastion_law" and m.get("uses"):
            out.append({"key": "bastion_law", "name": "Бастион закона", "effect": "reduce", "any": 1, "free": 1, "die": "1к8", "up": m["uses"], "left": m["uses"],
                        "up_name": "Сколько к8 потратить", "mark": m["id"], "note": f"в щите {m['uses']}к8"})
    return out


def fits(s, roll, whose, rage):
    """Подходит ли реакция s к броску: whose — me (попали по самому) или ally (по союзнику)."""
    need, hurt = (s.get("need") or "").split(), roll.get("inst") is not None      # hurt — урон без броска атаки
    saved = next((n[6:].split(",") for n in need if n.startswith("saved:")), None)          # ответ на пройденный спасбросок («Бдительное возмездие»)
    if (saved is None) != (not roll.get("saved")) or saved and roll["saved"] not in saved:
        return False
    if hurt and not s.get("any") or s.get("dts") and roll.get("dts") is not None and not set(s["dts"].split("+")) & set(roll["dts"]):
        return False
    if hurt and s.get("effect") == "back" and not roll.get("src"):
        return False                # ловушка: отвечать некому
    if ("miss" in need) != (roll.get("hit") is False and not hurt) or "melee" in need and (hurt or roll.get("ranged")):
        return False                # miss — ответ на промах; melee — только на рукопашную атаку
    return (whose in (s.get("on") or "me").split() and ("crit" not in need or roll.get("crit"))
            and ("mode" not in need or roll.get("mode") in ("adv", "dis")) and ("rage" not in need or rage))


def text_of(key, level, cost=""):
    """Что делает реакция, если заклинание наложено кругом level, и чем за неё платят."""
    return TEXTS[key].format(dice=1 + (level or 1)) + (f" ({cost})" if cost else "")


def owned(calc):
    """Реакции из REACTIONS, которые есть у героя, — с ценой для него: ячейкой, без ячейки или и так и так.
    Заклинание из книги, не подготовленное на сегодня, тоже считается: иначе галочка в листе пропадала бы и
    появлялась каждый день. Можно ли применить сейчас, решает offers."""
    spells = {sp["id"]: sp for sp in calc.get("spells") or []}
    by_class = {"uncanny": MC.lv(calc, "rogue", "Невероятное уклонение") >= 5, "deflect": MC.lv(calc, "monk", "Отражение снарядов") >= 3,
                "backlash": MC.sub_lv(calc, "barbarian", "wild_magic", "Нестабильная отдача") >= 10,
                "bend": MC.sub_lv(calc, "sorcerer", "wild", "Подчинение удачи") >= 6}
    out = []
    for key, name, _ in REACTIONS:
        sp = spells.get(SPELL_OF.get(key))
        if sp:
            ways = [w for w in sp.get("ways") or [] if w["id"] not in NO_REACTION]
            free = [w for w in ways if not w["slot"]]
            slot = len(free) < len(ways) or not ways
            cost = "без ячейки" * bool(free) + ", потом " * bool(free and slot) + f"ячейка {LEVEL[key]} круга" * slot
            out.append((key, name, text_of(key, LEVEL[key] if slot else RES_LEVEL.get(free[0]["res"], LEVEL[key]), cost)))
        elif by_class.get(key):
            out.append((key, name, text_of(key, 0)))
    for s in data_reacts(calc):        # реакции подклассов из данных
        out.append(("fx:" + s["key"], s["name"], fx_text(s, {}, calc)))
    return out


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["hero_reactions"] = lambda ch: owned(ch["calc"])

    def free_slot(ch, st, min_level):
        """Самая маленькая свободная ячейка не ниже min_level: ("1" | "pact", круг) или None."""
        tv = a.tracker_view(ch, st=st)
        for x in tv["slots"]:
            if x["level"] >= min_level and x["max"] > x["used"]:
                return str(x["level"]), x["level"]
        p = tv.get("pact")
        if p and p["level"] >= min_level and p["used"] < p["count"]:
            return "pact", p["level"]
        return None

    def payment(ch, st, key):
        """Чем герой сейчас заплатит за заклинание реакции: {slot, res, n, level, cost} или None — нечем. Сначала то, что
        ячейки не требует (по желанию, свой счётчик: «Дьявольское наследие», «Фирменное заклинание»), потом ячейка,
        в конце — общий запас вроде единиц чародейства."""
        found = []
        for w in a.spell_ways(ch, st).get(SPELL_OF[key]) or []:
            if w["id"] in NO_REACTION or w["res"] and w["cur"] < w["n"]:
                continue
            slot = free_slot(ch, st, LEVEL[key]) if w["slot"] else None
            if w["slot"] and not slot:
                continue
            shared = w["res"] in a.dnd_data.RES_UNITS
            if slot:
                cost = f"ячейка договора, {slot[1]} круг" if slot[0] == "pact" else f"ячейка {slot[1]} круга"
            elif shared:
                cost = w["label"]
            else:
                cost = "без ячейки" + (f", «{w['res_name']}»" if w["res"] else "")
            level = slot[1] if slot else RES_LEVEL.get(w["res"], LEVEL[key])
            found.append((2 if shared else 1 if slot else 0, len(found),
                          {"slot": slot, "res": w["res"], "n": w["n"], "level": level, "cost": cost}))
        return min(found)[2] if found else None

    def res_left(ch, st, key):
        """Сколько осталось в счётчике key: в трекере, а если его там ещё нет — полный запас по уровню."""
        if a.is_hd(key):
            return a.hd_left(ch["calc"], st)
        r = next((x for x in st["resources"] if x.get("key") == key), None)
        if r is not None:
            return r["cur"]
        return next((a.dnd_data.filled(p) for p in a.dnd_data.resource_presets(ch["data"], ch["calc"]) if p[0] == key), 0)

    def sorcery_left(ch, st):
        """Сколько единиц чародейства осталось."""
        return res_left(ch, st, "sorcery")

    def fx_offers(c, roll, whose, off):
        """Реакции подкласса героя c, подходящие к броску: [{id, name, text, die?}] — со счётчиком в запасе."""
        out = []
        rage = (c["st"].get("toggles") or {}).get("rage")
        names = None
        for s in reacts_of(c):
            if "fx:" + s["key"] in off or not fits(s, roll, whose, rage):
                continue
            if s.get("own") and not any(m.get("sp") == s["own"] for m in c["st"].get("marks") or []):          # только пока держится свой облик
                continue
            if s.get("ac_on") and not any(e["key"] == s["ac_on"] for e in c["st"].get("ac_effects") or []):          # «Песнь клинка» не звучит
                continue
            free = [x["level"] for x in a.tracker_view(c["ch"], st=c["st"])["slots"] if x["max"] > x["used"]] if s.get("slot") else []
            if s.get("slot") and not free:
                continue
            if s.get("half") == "hp" and not SM.half_hp(c["st"], a.char_ctx(c["ch"])):
                continue
            if s.get("mate") and not mate_near(c["ch"], s["mate"]):          # урон примет призванное существо — оно должно быть в бою
                continue
            by = roll.get("by") or roll.get("src") or ""
            if s.get("drop"):               # только когда хиты вот-вот упадут до 0: урон известен — точно, бросок атаки — когда осталось не больше половины
                cur = a.tracker.current_hp(c["st"], a.char_ctx(c["ch"])) or 0
                if roll.get("inst") is not None and roll["now"] < cur or roll.get("inst") is None and not SM.half_hp(c["st"], a.char_ctx(c["ch"])):
                    continue
            if s.get("foe") or s.get("foe_vs") or s.get("foe_not"):          # обидчик под своей меткой или нужного вида
                foe = a.combat_creature(by, c["ch"]["campaign_id"]) if by else None
                if s.get("foe") and not any(m.get("sp") == s["foe"] and m.get("src") == f"pc:{c['ch']['id']}" for m in ((foe or {}).get("st") or {}).get("marks") or []):
                    continue
                if s.get("foe_vs") and ((foe or {}).get("mon") or {}).get("type_key") not in s["foe_vs"] or \
                        ((foe or {}).get("mon") or {}).get("type_key") in (s.get("foe_not") or ()):
                    continue
            if s.get("res") and res_left(c["ch"], c["st"], s["res"]) < s.get("n", 1):
                continue
            act = next((x for x in SM.specs(c["calc"], ("act",)) if x["key"] == s["act"]), {}) if s.get("effect") == "act" else {}
            if act.get("res") and res_left(c["ch"], c["st"], act["res"]) < (act["n"] if isinstance(act.get("n"), int) else 1):          # действие, которое откроется, платить нечем
                continue
            if s.get("effect") == "ward" and not (a.tracker.ward_of(c["st"], c["calc"])[1] or {}).get("cur"):
                continue          # «Проекция защиты»: защита не создана или у неё 0 хитов
            text = fx_text(s, roll, c["calc"])
            if s.get("dts") and roll.get("inst") is not None:       # урон уже известен: сколько останется
                left = roll["with"](s["dts"].split("+"))
                if left >= roll["now"]:
                    continue                  # такое сопротивление уже есть
                text = f"сопротивление этому урону: {left} вместо {roll['now']}"
            if s.get("res"):
                names = names or {p[0]: p[1] for p in a.dnd_data.resource_presets(c["ch"]["data"], c["calc"])}
                word = names.get(s["res"]) or s.get("res_name") or "счётчик"
                text += f" (осталось применений: {res_left(c['ch'], c['st'], s['res'])})" if word == s["name"] else f" (−{s.get('n', 1)} {word})"
            if s.get("die") == "hd":        # сами Кости Хитов
                s = dict(s, die=f"1к{a.hit_dice_info(c['ch'], c['st'])[0]}")
            if free:
                text += f"; свободны круги: {', '.join(map(str, free))}"
            o = {"id": "fx:" + s["key"], "name": s["name"], "text": text + ("; реакцию не тратит" if s.get("free") else ""), **({"free": 1} if s.get("free") else {})}
            if s.get("die"):
                o["die"] = ["d", die_max(s["die"]), s.get("die_name") or f"{s['die']} для «{s['name']}»"]
            if free:                      # платит ячейкой: урон меньше на число за каждый её круг («Песнь защиты»)
                o["n"] = [max(free), "Круг ячейки"]
            if s.get("up"):               # сколько единиц потратить: «Глифы защиты» — по 1к6 за каждую руну
                most = s["left"] if s.get("left") else min(int(s["up"]), res_left(c["ch"], c["st"], s["res"]) // s.get("n", 1))
                if most > 1:
                    o["n"], o["die"] = [most, s.get("up_name") or "Сколько потратить"], ["d", most * die_max(s["die"]), f"Выпало всего, по {s['die']} за каждую"]
            out.append(o)
        return out

    def mate_near(ch, comp):
        """Живое призванное существо героя в бою — строка участника или None."""
        me = f"pc:{ch['id']}"
        for r in a.get_db().execute("SELECT c.* FROM combatants c JOIN combats b ON b.id = c.combat_id WHERE b.campaign_id = ? AND c.kind = 'enemy' AND (c.hp IS NULL OR c.hp > 0) ORDER BY c.position",
                                    (ch["campaign_id"],)).fetchall():
            ex = json.loads(r["extra"] or "{}")
            if ex.get("owner") == me and ex.get("comp") == comp:
                return r
        return None

    a.mate_near = mate_near

    def ally(cid, key, by=""):
        """Имя НПС отряда или спутника в бою, за которого герои могут вступиться реакцией, — или "": это враг, герой, фишка
        спрятана на поле, или бьют свои. by — кто нанёс урон."""
        def side(k):
            if k.startswith("pc:"):
                return "pc"
            _, row = a.combat_row_of(cid, k) if k else (None, None)
            return "" if row is None else "npc" if row["kind"] == "npc" or '"owner"' in (row["extra"] or "") else "foe"
        if side(key) != "npc" or side(by) == "pc" or side(by) == "npc" and by.startswith("en:"):
            return ""
        return a.combat_public_name(cid, a.combat_creature(key, cid))

    a.reaction_ally = ally

    def bend_asks(cid, tkey, roll_id, roll, attacker, target_name):
        """Попали по союзнику — окно у других героев в бою: «Подчинение удачи» чародея дикой магии и реакции подклассов
        «по союзнику» («Рунический щит», «Аура защитника», «Щит предков»…). Тот, по кому попали, видит свои в окне
        реакций (offers). Возвращает [(id, имя)]."""
        text = bend_text(roll or {})
        cb, _ = a.combat_row_of(cid, tkey)
        if cb is None or not a.combat_rules_of(cid)["ask_reactions"]:
            return []
        out = []
        for r in get_db().execute("SELECT ref_id FROM combatants WHERE combat_id = ? AND kind = 'pc'", (cb["id"],)).fetchall():
            key = f"pc:{r['ref_id']}"
            if key == tkey:
                continue
            c = ready(cid, key)
            if c is None:
                continue
            off = set(c["ch"]["data"].get("react_off") or [])
            offers_ = [{"id": "bend", "name": NAMES["bend"], "text": text}] if (
                text and "bend" in {k for k, _, _ in owned(c["calc"])} and "bend" not in off and sorcery_left(c["ch"], c["st"]) >= BEND_COST) else []
            offers_ += fx_offers(c, roll or {}, "ally", off)
            if not offers_:
                continue
            ask = "Подчинение удачи?" if [o["id"] for o in offers_] == ["bend"] else "Использовать реакцию?"
            data = {"offers": offers_, "name": c["name"], "at": time.time(), "victim": target_name,
                    "text": f"{target_name} под ударом: {attacker} попадает ({roll['total']}" + (f" против КД {roll['ac']}" if roll.get("ac") is not None and tkey.startswith("pc:") else "")
                            + (", критическое" if roll.get("crit") else "") + f"). {ask}",
                    "attacker": attacker, "spell": ""}
            rid = get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                                   (cid, key, c["owner"], roll_id, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
            out.append((rid, c["name"]))
        if out:
            a.bump(cid)
        return out

    a.reaction_bend_asks = bend_asks

    def hurt_offers(cid, tkey, inst, magical, src=None):
        """Кто и чем может ответить на урон герою, НПС отряда или спутнику tkey без броска атаки: он сам и другие герои в бою. inst — [{n, dt}] после
        спасброска, до защит; src — чем нанесли: {key — существо или "", name, spell}. → [(ключ героя, [предложения])]."""
        inst = [{"n": int(p.get("n") or 0), "dt": p.get("dt") or ""} for p in inst or [] if p.get("n")]
        if not inst or not tkey.startswith("pc:") and not ally(cid, tkey, (src or {}).get("key") or ""):
            return []

        def total(extra=()):
            d = a.target_damage(cid, tkey, [dict(p, dts=[p["dt"]] if p["dt"] else [], ru="") for p in inst], magical, extra=extra, spell=(src or {}).get("magic"))
            return d["total"] if d else 0
        roll = {"hit": True, "inst": inst, "dts": [p["dt"] for p in inst if p["dt"]], "with": total, "now": total(),
                "src": (src or {}).get("key") or "", "spell": (src or {}).get("spell") or ""}
        if not roll["now"] or not a.combat_rules_of(cid)["ask_reactions"]:
            return []
        out = [(tkey, offers(cid, tkey, roll))]
        cb, _ = a.combat_row_of(cid, tkey)
        for r in get_db().execute("SELECT ref_id FROM combatants WHERE combat_id = ? AND kind = 'pc'", (cb["id"],)).fetchall() if cb else ():
            key = f"pc:{r['ref_id']}"
            c = ready(cid, key) if key != tkey else None
            if c:
                out.append((key, fx_offers(c, roll, "ally", set(c["ch"]["data"].get("react_off") or []))))
        return [x for x in out if x[1]]

    def hurt_ask(cid, tkey, found, inst, magical, label, foot, src=None, **more):
        """Окна реакции на урон герою tkey, found — из hurt_offers. more: gs и row — спасбросок по области; before — хиты до
        уже нанесённого урона. → номера окон."""
        victim, out, hit = a.combat_creature(tkey, cid) if found else None, [], f"{tkey}@{time.time():.6f}"
        vname = (victim["name"] if tkey.startswith("pc:") else a.combat_public_name(cid, victim)) if victim else ""
        for key, offers_ in found:
            c = victim if key == tkey else a.combat_creature(key, cid)
            data = dict({"offers": offers_, "text": f"{label}." if key == tkey else f"Урон получает союзник ({vname}). {label}.",
                         "attacker": (src or {}).get("key") and src.get("name") or label, "name": c["name"], "spell": "", "at": time.time(), "foot": foot,
                         "of": tkey, "victim": vname, "hit": hit, "magic": bool((src or {}).get("magic")),        # урон заклинания: «Аура опеки»
                         "by": (src or {}).get("key") or "",
                         "inst": [{"n": p["n"], "dt": p.get("dt") or ""} for p in inst if p.get("n")], "magical": bool(magical)}, **more)
            out.append(get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, data, created_at) VALUES (?, ?, ?, ?, ?)",
                                        (cid, key, c["owner"], json.dumps(data, ensure_ascii=False), a.now())).lastrowid)
        if out:
            a.bump(cid)
        return out

    a.hurt_offers = hurt_offers

    def hurt_save(cid, gid, gs, r, inst):
        """Герой бросил спасбросок по области — предложить реакцию, пока Мастер не применил урон."""
        if r.get("react_asks"):
            return
        src = GS.source(gs)
        found = hurt_offers(cid, r["key"], inst, gs.get("magical"), src)
        n = sum(p["n"] for p in inst or [])
        r["react_asks"] = hurt_ask(cid, r["key"], found, inst, gs.get("magical"), f"{gs['label']} — " + ("" if gs.get("nosave") else "успех, " if r["ok"] else "провал, ") + f"{n} урона",
                                   "Мастер ещё не применил урон.", src, gs=gid, row=r["key"])

    a.hurt_save = hurt_save

    def hurt_done(cid, tkey, found, inst, magical, label, before, amount, src=None, asked=()):
        """Урон уже записан: окно с возвратом лишнего. asked — вопросы, заданные до «Применить»: кто не успел ответить,
        отвечает уже на возврат; урона не вышло — отвечать не на что."""
        back = {"hp": before[0], "temp": before[1], "n": amount}
        for rid in asked:
            r = get_db().execute("SELECT * FROM reaction_asks WHERE id = ? AND status = 'wait'", (rid,)).fetchone()
            if r is None:
                continue
            if amount:
                d = json.loads(r["data"])
                d.pop("gs", None)
                d.update(before=back, at=time.time(), foot="Урон уже записан: лишние хиты вернутся сами.")
                get_db().execute("UPDATE reaction_asks SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), rid))
            else:
                get_db().execute("UPDATE reaction_asks SET status = 'skipped' WHERE id = ?", (rid,))
            a.bump(cid)
        if amount and not asked:
            hurt_ask(cid, tkey, found, inst, magical, f"{label} — {amount} урона", "Урон уже записан: лишние хиты вернутся сами.", src, before=back)

    a.hurt_done = hurt_done

    def hurt_answer(cid, d, rd, key, c, st, snap):
        """Ответ на окно урона: rd — что сделала реакция (resist, reduce, half, void — без урона, ward — урон в Магическую
        защиту, take — урон на себя). key, c, st — герой, который ответил; урон получил d["of"]. → строка для лога; st изменён."""
        victim = d.get("of") or key
        parts = [dict(p, dts=[p["dt"]] if p["dt"] else [], ru="") for p in d["inst"]]
        dmg = lambda who, extra=(): a.target_damage(cid, who, parts, d.get("magical"), extra=extra, spell=d.get("magic"))["total"]      # noqa: E731
        notes = []
        ward = lambda n: n - a.tracker.ward_take(st, c["calc"], n, f"{d.get('victim', '')} ← {c['name']}", notes)      # noqa: E731
        if d.get("gs"):
            row = get_db().execute("SELECT * FROM group_saves WHERE id = ? AND status = 'open'", (d["gs"],)).fetchone()
            gs = json.loads(row["data"]) if row else {"rows": []}
            r = next((x for x in gs["rows"] if x["key"] == d.get("row")), None)
            if r is not None:
                if rd.get("resist"):
                    r["resist"] = sorted(set(r.get("resist") or []) | set(rd["resist"]))
                if rd.get("half"):
                    r["halved"] = True
                if rd.get("ward"):
                    rd["reduce"] = ward(GS.with_react(dmg(victim, r.get("resist") or ()), r))
                if rd.get("reduce"):
                    r["reduce"] = int(r.get("reduce") or 0) + rd["reduce"]
                if rd.get("echo"):
                    r["echo"] = rd["echo"]
                if rd.get("take"):
                    r["taken"] = {"key": key, "name": c["name"], "pure": rd["take"] == "pure"}
                r["react"] = "; ".join(x for x in (r.get("react"), rd.get("name", "") + ("" if victim == key else f" ({c['name']})")) if x)
                get_db().execute("UPDATE group_saves SET data = ? WHERE id = ?", (json.dumps(gs, ensure_ascii=False), d["gs"]))
            return "; ".join(notes)
        b = d.get("before")
        if b and rd.get("echo") and victim == key:
            return echoed(cid, d, rd, b["n"], c, st, snap)
        if not b or not any(rd.get(k) for k in ("resist", "reduce", "half", "void", "ward", "take")):
            return ""
        own = victim == key
        vs = None if own else a.subject_by_key(victim, cid, snap)
        if not own and vs is None:
            return f"{d.get('victim', '')}: вернуть хиты уже некому"          # спутник исчез, как только хиты кончились
        n = b["n"]
        if rd.get("void") or rd.get("take"):
            saved = n
        elif rd.get("ward"):
            saved = ward(n)
        elif rd.get("half"):
            saved = n - n // 2
        else:
            saved = (dmg(victim) - dmg(victim, rd["resist"]) if rd.get("resist") else 0) + (rd.get("reduce") or 0)
        saved = min(n, saved)
        left = n - saved
        vst, vctx = (st, a.char_ctx(c["ch"])) if own else vs[:2]
        lost = lambda n: (min(b["temp"], n), min(b["hp"], max(0, n - b["temp"])))      # noqa: E731 — (временные, хиты)
        (t0, h0), (t1, h1) = lost(b["n"]), lost(left)
        if h0 > h1:
            a.tracker.apply(vst, vctx, a._OpForm(op="heal", n=h0 - h1), [])
        if t0 > t1:
            vst["temp"] = int(vst.get("temp") or 0) + t0 - t1
        if not own:
            vs[2]()
            cb, _ = a.combat_row_of(cid, victim)
            if cb is not None and vs[5]:
                a.check_defeat(get_db(), cb, vs[5], vst, vctx)
        for x in get_db().execute("SELECT id, data FROM reaction_asks WHERE campaign_id = ? AND status = 'wait'", (cid,)).fetchall():
            other = json.loads(x["data"] or "{}")          # помочь той же цели могут и другие: им остался меньший урон
            if other.get("hit") and other["hit"] == d.get("hit") and other.get("before"):
                other["before"]["n"] = left
                get_db().execute("UPDATE reaction_asks SET data = ? WHERE id = ?", (json.dumps(other, ensure_ascii=False), x["id"]))
        if rd.get("take"):
            mine = n if rd["take"] == "pure" else dmg(key)
            a.tracker.apply(st, a.char_ctx(c["ch"]), a._OpForm(op="damage", n=mine), notes)
            return "; ".join([f"урон {mine}"] + notes)
        least = a.campaign_rules(cid)["nums"]["conc_dc"]
        return "; ".join([("" if own else f"{d.get('victim', '')}: ") + f"урон {left} вместо {n}"
                          + (f"; Сл концентрации теперь {max(least, left // 2)}" if left and n // 2 > least else "")] + notes)

    def echoed(cid, d, rd, n, c, st, snap):
        """Урон n уже записан, реакция выбрана после: поглощение возвращает хиты и лечит, зеркало бьёт обидчика."""
        ctx, e, notes = a.char_ctx(c["ch"]), rd["echo"], []
        if e["do"] in ("drink", "soak"):
            left = SM.echo_before(cid, e, n, st, ctx, notes)
            if n > left:
                a.tracker.apply(st, ctx, a._OpForm(op="heal", n=n - left), [])
        elif e["do"] == "gain":
            SM.echo_after(e, n, st, ctx, None, notes)
        else:
            foe = a.subject_by_key(d.get("by") or "", cid, snap) if d.get("by") else None
            if SM.echo_after(e, n, st, ctx, (foe[0], foe[1], foe[4]) if foe else None, notes):
                foe[2]()
                cb, _ = a.combat_row_of(cid, d["by"])
                if cb is not None and foe[5]:
                    a.check_defeat(get_db(), cb, foe[5], foe[0], foe[1])
        return "; ".join(x.rstrip(".") for x in notes)

    def ready(cid, key, free=False):
        """Герой в бою, который может потратить реакцию прямо сейчас, или None. free — ответу реакция не нужна."""
        c = a.combat_creature(key, cid)
        if c is None or c["kind"] != "pc" or a.tracker.current_hp(c["st"], a.char_ctx(c["ch"])) == 0:
            return None
        _, row = a.combat_row_of(cid, key)
        spent = row is None or json.loads(row["econ"] or "{}").get("reaction")
        return None if spent and not (free and row is not None) or a.tracker.has_incap(c["st"]) or a.marks_mod.no_reaction(c["st"].get("marks")) else c

    def offers(cid, tkey, roll=None, spell_cast=False):
        """Какие реакции героя подходят: [{id, name, text}] — пусто, если реакция потрачена или спрашивать не нужно."""
        if not tkey.startswith("pc:") or not a.combat_rules_of(cid)["ask_reactions"]:
            return []
        c = ready(cid, tkey)
        if c is None:          # реакция потрачена, но есть ответы, которым она не нужна: камень Владыки гениев, Кости Хитов
            c = ready(cid, tkey, True) if roll and roll.get("hit") and not spell_cast else None
            mine = c and any(s.get("free") for s in reacts_of(c))
            return [o for o in fx_offers(c, roll, "me", set(c["ch"]["data"].get("react_off") or [])) if o.get("free")] if mine else []
        off = set(c["ch"]["data"].get("react_off") or [])
        calc = c["calc"]
        spells = {sp["id"] for sp in calc.get("spells") or [] if sp.get("castable") and not sp.get("ritual_only")}
        own = {k for k, _, _ in owned(calc)}
        out = []

        def add(key, text=None):
            """Предложить реакцию; заклинание — только если его можно наложить и есть чем заплатить."""
            if key in off:
                return
            pay = None
            if key in SPELL_OF:
                pay = payment(c["ch"], c["st"], key) if SPELL_OF[key] in spells else None
                if pay is None:
                    return
            cost = pay["cost"] if pay else ""
            out.append({"id": key, "name": NAMES[key],
                        "text": f"{text} ({cost})" if text and cost else text or text_of(key, pay["level"] if pay else 0, cost)})
        if spell_cast:
            add("counterspell")
            return out
        if not roll or not roll.get("hit"):
            return out
        if roll.get("inst") is not None:        # урон без броска атаки: заклинание по области, дыхание, ловушка
            best = min(((roll["with"]([t]), t) for t in roll["dts"] if t in ELEMENTS), default=(roll["now"], ""))
            if best[0] < roll["now"]:
                add("absorb", f"сопротивление урону «{CR.DTYPE_RU[best[1]]}» до начала вашего хода: {best[0]} вместо {roll['now']}")
            if roll["spell"] == MISSILE:
                add("shield", "«Волшебная стрела» не наносит вам урона, +5 к КД")
            if "backlash" in own and c["st"].get("toggles", {}).get("rage"):
                add("backlash")
            if roll["src"]:
                add("rebuke")
            return out + fx_offers(c, roll, "me", off)
        ac = roll.get("ac")
        miss = ac is not None and not roll.get("crit") and roll["total"] < ac + 5
        add("shield", "+5 к КД, " + ("станет промахом" if miss else "но всё равно попадание"))
        if "uncanny" in own:
            add("uncanny")
        if "deflect" in own and roll.get("ranged"):
            add("deflect")
        if "backlash" in own and c["st"].get("toggles", {}).get("rage"):
            add("backlash")
        if "bend" in own and bend_text(roll) and sorcery_left(c["ch"], c["st"]) >= BEND_COST:
            add("bend", bend_text(roll))
        dt = CR.dtype_id(roll.get("dtype") or "")
        if dt in ELEMENTS:
            add("absorb", f"сопротивление урону «{CR.DTYPE_RU[dt]}» до начала вашего хода")
        add("rebuke")
        out += fx_offers(c, roll, "me", off)            # реакции подкласса из данных
        return out

    def ask(cid, tkey, roll_id, roll, attacker, spell_name=""):
        """Создать окно «Использовать реакцию?» у игрока; вернуть id или None."""
        o = offers(cid, tkey, roll, spell_cast=bool(spell_name))
        if not o:
            return None
        c = a.combat_creature(tkey, cid)
        text = (f"{attacker} накладывает заклинание{(' «' + spell_name + '»') if spell_name not in ('', '—') else ''}. Контрзаклинание?" if spell_name
                else f"{attacker} попадает по вам ({roll['total']}" + (", критическое" if roll.get("crit") else "") + "). Использовать реакцию?")
        data = {"offers": o, "text": text, "attacker": attacker, "name": c["name"], "spell": spell_name, "at": time.time()}
        rid = get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                               (cid, tkey, c["owner"], roll_id, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        a.bump(cid)
        return rid

    a.reaction_ask = ask

    def roll_taken(cid, roll_id):
        """Мастер записал удар, не дождавшись ответа: вопросы по этому броску закрываются, как по кнопке «Не ждать», —
        иначе опоздавший ответ тратил реакцию и ячейку, а в записанном ударе уже ничего не менял. Вопросы, которых Мастер
        не ждёт (before: ответ на промах), остаются."""
        db, shut = get_db(), 0
        for r in db.execute("SELECT id, data FROM reaction_asks WHERE roll_id = ? AND status = 'wait'", (roll_id,)).fetchall():
            d = json.loads(r["data"] or "{}")
            if d.get("before"):
                continue
            db.execute("UPDATE reaction_asks SET status = 'skipped', data = ? WHERE id = ?", (json.dumps(dict(d, late=1), ensure_ascii=False), r["id"]))
            shut += 1
        if shut:
            a.bump(cid)

    a.reaction_roll_taken = roll_taken

    def miss_ask(cid, tkey, roll_id, roll, attacker):
        """По герою промахнулись — реакции, которые отвечают на промах (need: miss): «Танец огня», «Извлечение аспектов». Мастер их не ждёт."""
        c = ready(cid, tkey) if tkey.startswith("pc:") and a.combat_rules_of(cid)["ask_reactions"] else None
        o = fx_offers(c, roll, "me", set(c["ch"]["data"].get("react_off") or [])) if c else []
        if not o:
            return
        data = {"offers": o, "text": f"{attacker} промахивается по вам. Использовать реакцию?", "attacker": attacker, "name": c["name"], "at": time.time(), "before": [1, 0]}
        get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (cid, tkey, c["owner"], roll_id, json.dumps(data, ensure_ascii=False), a.now()))
        a.bump(cid)

    a.reaction_miss_ask = miss_ask

    def saved_ask(cid, gs, r):
        """Герой, НПС отряда или спутник прошёл спасбросок, который навязал враг, — реакции, которые этого ждут (need: saved):
        «Бдительное возмездие» бьёт того, кто заставил спасаться. Спрашиваем один раз за строку."""
        foe, key = gs.get("actor") or "", r["key"]
        if not r.get("ok") or gs.get("nosave") or r.get("saved_asked") or not foe or foe.startswith("pc:") or ally(cid, foe) or \
                not key.startswith("pc:") and not ally(cid, key, foe) or not a.combat_rules_of(cid)["ask_reactions"]:
            return
        cb, _ = a.combat_row_of(cid, key)
        roll = {"hit": True, "saved": gs["ab"], "src": foe, "by": foe}
        for x in get_db().execute("SELECT ref_id FROM combatants WHERE combat_id = ? AND kind = 'pc'", (cb["id"],)).fetchall() if cb else ():
            hero = f"pc:{x['ref_id']}"
            c = ready(cid, hero)
            o = fx_offers(c, roll, "me" if hero == key else "ally", set(c["ch"]["data"].get("react_off") or [])) if c else []
            if not o:
                continue
            r["saved_asked"] = 1
            who = "Вы прошли" if hero == key else f"{r['name']}: пройден"
            data = {"offers": o, "text": f"{who} спасбросок {SM.ABBR[gs['ab']]} ({gs['label']}). Ответить?", "attacker": gs.get("actor_name") or "Враг", "name": c["name"], "at": time.time(),
                    "by": foe, "before": [1, 0]}           # Мастер этой реакции не ждёт
            get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, NULL, ?, ?)",
                             (cid, hero, c["owner"], json.dumps(data, ensure_ascii=False), a.now()))
            a.bump(cid)

    a.saved_ask = saved_ask

    def strike_ask(cid, tkey, info):
        """Умение info удержало героя на ногах («Непоколебимая стойкость») — реакция, которая открывается этим («Орочье буйство»)."""
        c = ready(cid, tkey) if tkey.startswith("pc:") and a.combat_rules_of(cid)["ask_reactions"] else None
        off = set(c["ch"]["data"].get("react_off") or []) if c else ()
        o = [{"id": "fx:" + s["key"], "name": s["name"], "text": fx_text(s, {}, c["calc"])}
             for s in (data_reacts(c["calc"]) if c else ()) if s.get("effect") == "strike" and s.get("guard") == info["res"] and "fx:" + s["key"] not in off]
        if not o:
            return
        data = {"offers": o, "text": f"«{info['name']}»: вы остались на ногах с 1 хитом. Ударить в ответ?", "attacker": "", "name": c["name"], "at": time.time(),
                "before": [1, 0]}           # отвечать можно дольше: Мастер этой реакции не ждёт
        get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, NULL, ?, ?)",
                         (cid, tkey, c["owner"], json.dumps(data, ensure_ascii=False), a.now()))
        a.bump(cid)

    a.reaction_strike_ask = strike_ask

    def live_for(uid):
        out, queue = [], {}
        for r in get_db().execute("SELECT * FROM reaction_asks WHERE owner_id = ? AND status = 'wait' ORDER BY id", (uid,)):
            d = json.loads(r["data"] or "{}")
            wait = WAIT_BACK if d.get("before") else WAIT if not d.get("spell") else 60
            if not d.get("gs") and time.time() - d.get("at", 0) > wait:      # gs — ждёт, пока Мастер не применит урон
                continue
            out.append({"key": f"ra-{r['id']}", "type": "reaction", "rid": r["id"], "name": d["name"], "text": d["text"],
                        "offers": d["offers"], "url": url_for("reaction_answer", rid=r["id"]), "left": max(1, int(wait - (time.time() - d["at"]))), "foot": d.get("foot", ""), "title": d.get("title", "")})
            if d.get("inst") is not None:
                queue.setdefault(r["target"], []).append((out[-1], d.get("victim", "")))
        for asks in queue.values():           # урон задел нескольких, а реакция одна: сразу видно, кого ещё можно прикрыть
            for i, (o, _) in enumerate(asks):
                if asks[i + 1:]:
                    o["foot"] += " Реакция у вас одна, а урон получают ещё: " + ", ".join(dict.fromkeys(v for _, v in asks[i + 1:])) + "."
        return out

    a.reactions_live = live_for

    @app.route("/reaction/<int:rid>")
    @a.login_required
    def reaction_state(rid):
        """Мастер ждёт ответа: {status, answer, text, roll} — итог атаки после реакции."""
        if not a.is_admin():
            abort(403)
        r = get_db().execute("SELECT * FROM reaction_asks WHERE id = ?", (rid,)).fetchone()
        if r is None:
            abort(404)
        d = json.loads(r["data"] or "{}")
        expired = r["status"] == "wait" and time.time() - d.get("at", 0) > WAIT
        out = {"ok": True, "status": "skipped" if expired else r["status"], "answer": d.get("answer"), "note": d.get("note", ""),
               "name": d.get("name"), "left": max(0, int(WAIT - (time.time() - d.get("at", 0))))}
        if r["roll_id"]:          # по одному броску могут спрашивать нескольких («Щит» у цели, «Подчинение удачи» у чародея)
            asks = get_db().execute("SELECT * FROM reaction_asks WHERE roll_id = ? ORDER BY id", (r["roll_id"],)).fetchall()
            if len(asks) > 1:
                ds = [(x, json.loads(x["data"] or "{}")) for x in asks]
                waiting = [x for x, dx in ds if x["status"] == "wait" and time.time() - dx.get("at", 0) <= WAIT]
                done = [(x, dx) for x, dx in ds if x["status"] == "answered"]
                out.update(status="wait" if waiting else "answered" if done else "skipped",
                           name=", ".join(dx.get("name", "") for _, dx in (done or ds)),
                           note="; ".join(dx.get("note", "") for _, dx in done if dx.get("note")),
                           left=max(int(WAIT - (time.time() - dx.get("at", 0))) for _, dx in ds) if waiting else 0)
        if r["roll_id"]:
            roll = get_db().execute("SELECT data FROM attack_rolls WHERE id = ?", (r["roll_id"],)).fetchone()
            if roll:
                rd = json.loads(roll["data"])
                out["hit"], out["crit"] = rd.get("hit"), rd.get("crit")
                if rd.get("redo") and not rd.get("redo_done"):     # «Защищающая вспышка», «Рунический щит»: второй к20
                    out.update(redo=rd["redo"], redo_url=url_for("attack_redo", cid=r["campaign_id"], rid=r["roll_id"]))
        return out

    def answer_dmg(cid, key, name, title, foe, dice, dt, save="", dc=None, half=False, keep=""):
        """Ответный урон обидчику foe: карточка Мастеру «Применить» — с его спасброском или без (save пусто). dice — число или кости
        («2к8»: выпавшее вписывают в карточке); keep — урон и при успехе, а провал ещё и отталкивает. → получилось ли."""
        if not foe or a.combat_creature(foe, cid) is None:
            return False
        ids = CR.types_all(dt or "")
        a.group_save_create(cid, key, name, f"{title} ({name})" + (f", провал — оттолкнуть {keep}" if keep else ""), save or "con", int(dc or 0) if save else 0, half, [], dt if len(ids) != 1 else "", "", [foe], True,
                            nosave=not save, keep=bool(keep), need=[{"dice": str(dice), "dt": ids[0] if len(ids) == 1 else ""}])
        return True

    def fx_apply(s, dv, rd, d, c, st, row, key):
        """Эффект реакции подкласса на бросок атаки rd → строка для лога и окна Мастера."""
        e, nm, who = s.get("effect"), s["name"], d.get("attacker", "")
        if e in ("dis", "reroll"):
            rd["redo"] = e
            return nm + (": помеха — Мастер бросает второй к20, берётся меньший" if e == "dis" else ": атакующий перебрасывает к20")
        if e == "uncrit":
            rd["crit"] = False
            return nm + ": критическое попадание стало обычным"
        if e == "half" and s.get("dts"):      # «Мгновенное сопротивление»: только свои виды урона
            rd["resist"] = sorted(set(rd.get("resist") or []) | set(s["dts"].split("+")))
            whole = rd.get("inst") is not None or CR.PHYS & set(s["dts"].split("+"))
            return nm + ": сопротивление " + ("этому урону" if whole else "стихийной части урона")
        if e == "half":
            rd["half"] = True
            return nm + ": урон вдвое меньше"
        if e == "reduce":
            dv = s.get("flat") or dv          # сколько отнять, известно без кости: «Ужасающий лик» нежити
            rd["reduce"] = (rd.get("reduce") or 0) + dv
            if s.get("back_force") and rd.get("inst") is None:          # «Мстительные предки»: отведённый урон — атаковавшему
                answer_dmg(c["ch"]["campaign_id"], key, c["name"], s["name"], d.get("foe"), dv, "силовое поле")
            return f"{nm}: урон −{dv}" + (f"; {dv} силовым полем — {who}" if s.get("back_force") and rd.get("inst") is None else "")
        if e == "minus":
            if rd.get("total") is None:
                return f"{nm}: −{dv} к броску атаки"
            before = rd["total"]
            rd["total"] -= dv
            miss = not rd.get("crit") and rd.get("ac") is not None and rd["total"] < rd["ac"]
            if miss:
                rd["hit"] = False
            return f"{nm}: −{dv} к броску атаки ({before} → {rd['total']})" + (", стало промахом" if miss else ", всё равно попадание")
        if e == "ac" and s.get("till"):     # «Стена сверкающей стали»: результат своей атаки заменяет КД до конца следующего хода
            ac = rd.get("ac")
            if ac is None or dv <= ac:
                return f"{nm}: {dv} — не выше КД, всё равно попадание"
            miss = not rd.get("crit") and rd.get("total") is not None and rd["total"] < dv
            if miss:
                rd["hit"] = False
            a.ac_effects.add(st, "custom", value=dv - ac, label=s["name"], rounds=2, source=key)
            return f"{nm}: КД {dv} вместо {ac} до конца следующего хода" + (", стало промахом" if miss else ", всё равно попадание")
        if e == "ac":                       # «Защитные крылья»: КД выше только против этой атаки
            miss = not rd.get("crit") and None not in (rd.get("total"), rd.get("ac")) and rd["total"] < rd["ac"] + s["add"]
            if miss:
                rd["hit"] = False
            return f"{nm}: +{s['add']} к КД против этой атаки" + (", стало промахом" if miss else ", всё равно попадание")
        if e == "cancel":
            if rd.get("mode") not in ("adv", "dis") or not rd.get("d1"):
                return nm + ": у броска не было ни преимущества, ни помехи"
            rd.update(roll_after(rd, rd["d1"]), mode="normal")
            return f"{nm}: без преимущества и помехи — к20 {rd['d1']}, итог {rd['total']}" + ("" if rd["hit"] else ", стало промахом")
        if e == "vanish":
            till = s.get("till") or "start"      # end — до конца следующего хода («Исчезновение» гнома)
            until = {"who": f"cb:{row['id']}", "when": till, "skip": 1 if till == "end" and SM.turn_now(c["ch"]["campaign_id"]) == row["id"] else 0} if row else None
            a.tracker.add_condition(st, a.char_ctx(c["ch"]), "invisible", None if until else 1, until, [], None, (s.get("brk"), s["name"]))
            if till == "end":
                return nm + ": невидимость до конца следующего хода"
            return nm + ": невидимость до начала вашего хода, телепорт на 60 фт."
        if e == "back":
            dc = s.get("dc") or (c["calc"].get("spell") or {}).get("dc")
            answer_dmg(c["ch"]["campaign_id"], key, c["name"], s["name"], d.get("foe"), s["dice"], s.get("dt"), s.get("save") if dc else "", dc, bool(s.get("half")), s.get("keep") or "")
            return f"{nm}: {s['dice']} {s.get('dt', '')} — {who}" + (f", спасбросок {SM.ABBR[s['save']]}" + (f" Сл {dc}" if dc else "") + (", при успехе половина" if s.get("half") else "")
                                                                   if s.get("save") else "")
        if e == "evade":                    # «Удача плута», «Сила роя»: удар мимо или достался не вам
            pal = mate_near(c["ch"], s["mate"]) if s.get("mate") else None
            if pal is not None and rd.get("inst") is not None:          # урон уже известен — сразу призванному существу
                subj = a.subject_by_key(f"en:{pal['id']}", c["ch"]["campaign_id"], a.g.get("snap_last") or a.Snapshot())
                a.tracker.apply(subj[0], subj[1], a._OpForm(op="damage", n=rd["now"]), [])
                subj[2]()
                rd["void"] = True
                return f"{nm}: {rd['now']} урона получает {pal['name']}"
            rd["hit" if rd.get("inst") is None else "void"] = rd.get("inst") is not None
            if pal is not None:
                return f"{nm}: удар принимает {pal['name']} — урон запишите по нему"
            return f"{nm}: " + (s.get("say") or "урона нет")
        if e in ECHO:                        # сколько именно — станет известно, когда урон запишут
            rd["echo"] = {k: s[k] for k in ("name", "res", "dt", "part") if s.get(k)} | {"do": e, "key": key}
            return f"{nm}: {ECHO[e]}"
        if e == "strike":                    # сам удар — в окне действия, уже реакцией
            return nm
        if e == "ward" and rd.get("inst") is not None:
            rd["ward"] = True
            return f"{nm}: урон сначала принимает Магическая защита"
        if e == "ward":
            rd["ward_by"] = key
            _, ward = a.tracker.ward_of(st, c["calc"])
            return f"{nm}: урон по {d.get('victim') or 'союзнику'} сначала принимает защита {c['name']} ({ward['cur'] if ward else 0} хитов)"
        if e == "take" and rd.get("inst") is not None:
            rd["take"] = "pure" if s.get("pure") else "own"
            return f"{nm}: вместо союзника ({d.get('victim', '')}) урон получает {c['name']}"
        if e == "take":
            rd["redirect"], rd["redirect_name"] = key, c["name"]
            return f"{nm}: урон по {d.get('victim') or 'союзнику'} получает {c['name']}"
        return nm

    @app.route("/reaction/<int:rid>/answer", methods=["POST"])
    @a.login_required
    def reaction_answer(rid):
        """Ответ игрока (или «Не ждать» Мастера): реакция тратится, эффект применяется сам."""
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        r = db.execute("SELECT * FROM reaction_asks WHERE id = ?", (rid,)).fetchone()
        if r is None:
            abort(404)
        if not (a.is_admin() or r["owner_id"] == a.current_user()["id"]):
            abort(403)
        d = json.loads(r["data"] or "{}")
        cid = r["campaign_id"]
        if r["status"] != "wait":
            return {"ok": False, "error": LATE if d.get("late") else "Уже ответили."}, 409
        choice = request.form.get("choice", "no")
        if choice != "no" and choice not in {o["id"] for o in d["offers"]}:
            abort(400)
        name = NAMES.get(choice) or next((o["name"] for o in d["offers"] if o["id"] == choice), "")
        if choice == "no":
            db.execute("UPDATE reaction_asks SET status = ?, data = ? WHERE id = ?",
                       ("skipped", json.dumps(dict(d, answer="no"), ensure_ascii=False), rid))
            if a.is_admin() and r["roll_id"]:      # «Не ждать» Мастера — не ждать никого по этому броску
                db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE roll_id = ? AND status = 'wait'", (r["roll_id"],))
            db.commit()
            return {"ok": True}
        c = a.combat_creature(r["target"], cid)
        snap = a.Snapshot().char(c["ch"]["id"])
        st = a.load_char_state(c["ch"]["id"])
        cb, row = a.combat_row_of(cid, r["target"])
        roll_row = db.execute("SELECT * FROM attack_rolls WHERE id = ?", (r["roll_id"],)).fetchone() if r["roll_id"] else None
        if roll_row is not None and roll_row["used"] and not d.get("before"):      # удар уже записан: менять в нём нечего
            db.execute("UPDATE reaction_asks SET status = 'skipped', data = ? WHERE id = ?", (json.dumps(dict(d, late=1), ensure_ascii=False), rid))
            db.commit()
            return {"ok": False, "error": LATE}, 409
        rd = json.loads(roll_row["data"]) if roll_row else {}
        if d.get("inst") is not None:          # урон без броска атаки
            rd = {"inst": d["inst"], "name": name}
        note, href, calls = "", "", True          # calls — ответ и правда тратит реакцию

        spent, pay = "", None
        if choice in SPELL_OF and choice != "counterspell":      # за «Контрзаклинание» платят в окне действия
            pay = payment(c["ch"], st, choice)
            if pay is None:
                return {"ok": False, "error": "Заплатить за заклинание уже нечем."}, 409
            paid = []
            if pay["res"]:
                text, err = a.spend_resource(st, a.char_ctx(c["ch"]), pay["res"], pay["n"])
                if err:
                    return {"ok": False, "error": err}, 409
                paid.append(text)
            if pay["slot"]:
                key, lvl = pay["slot"]
                if key == "pact":
                    st["pact_used"] += 1
                    paid.append(f"ячейка договора ({lvl} круг)")
                else:
                    st["slots_used"][key] = st["slots_used"].get(key, 0) + 1
                    paid.append(f"ячейка {lvl} круга")
            spent = ", ".join(paid) or "без ячейки"
            ward_notes = []
            SM.on_spell(c["calc"], st, a.char_ctx(c["ch"]), SPELL_OF[choice], pay["level"] if pay["slot"] else 0, ward_notes)
        if choice == "shield":
            a.ac_effects.add(st, "shield", source=r["target"], who=f"cb:{row['id']}" if row else "")
            if rd.get("inst") is not None:
                rd["void"] = True
                note = "Щит: «Волшебная стрела» не наносит урона, +5 к КД"
            elif rd and rd.get("ac") is not None and not rd.get("crit") and rd["total"] < rd["ac"] + 5:
                rd["hit"] = False
                note = "Щит: +5 к КД, стало промахом"
            else:
                note = "Щит: +5 к КД, но всё равно попадание"
        elif choice == "uncanny":
            rd["half"] = True
            note = "Невероятное уклонение: урон вдвое меньше"
        elif choice == "deflect":
            try:
                d10 = max(1, min(10, int(request.form.get("d10", ""))))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало на к10."}, 400
            mods = {x["id"]: a.dnd_data.mod(x["score"]) for x in c["calc"]["abilities"]}
            rd["reduce"] = d10 + mods["dex"] + MC.num(c["calc"], "monk", "Отражение снарядов", "plus")
            note = f"Отражение снарядов: урон −{rd['reduce']}"
        elif choice == "absorb":
            dt = CR.dtype_id(rd.get("dtype") or "")
            if rd.get("inst") is not None:
                dt = max((p for p in rd["inst"] if p["dt"] in ELEMENTS), key=lambda p: p["n"])["dt"]
                rd["resist"] = [dt]
            M.add(st, "resist", f"Поглощение стихий: сопротивление ({CR.DTYPE_RU.get(dt, '')})", dt=dt, src=r["target"],
                  until={"who": f"cb:{row['id']}", "when": "start", "skip": 0} if row else None, rounds=None if row else 1)
            note = "Поглощение стихий: сопротивление этому урону"
        elif choice == "rebuke":
            mine = MC.spell_part(c["calc"], SPELL_OF[choice]).get("spell")
            dc = (mine or {}).get("dc")
            if str(pay["res"] or "").startswith("gift_"):       # дал Мастер: Сл от характеристики, выбранной при выдаче
                dc = (hero_gifts.nums(c["calc"], SPELL_OF[choice], "gift") or mine)["dc"]
            elif pay["res"] or dc is None:        # от расы или черты, а не от класса: Сл от характеристики расы, иначе от Харизмы
                race = c["calc"]["race_spells"].get(SPELL_OF[choice])
                dc = race["dc"] if race else 8 + c["calc"]["prof_n"] + next(a.dnd_data.mod(x["score"]) for x in c["calc"]["abilities"] if x["id"] == "cha")
            note = f"Адское возмездие: {1 + pay['level']}к10 огнём по {d['attacker']}, спасбросок ЛОВ Сл {dc}"
        elif choice == "counterspell":
            href = url_for("action", cid=cid, actor=r["target"], ty="spell", pick="src-spell=counterspell", econ="reaction", paid=1,
                           next=url_for("party", cid=cid) + "#combat")
            note = "Контрзаклинание: если круг заклинания выше ячейки, нужна проверка Сл 10 + круг"
        elif choice == "backlash":
            note = "Нестабильная отдача: новый всплеск дикости, бросьте к8"
        elif choice.startswith("fell:"):          # рядом погиб враг: «Хранитель душ», безделушка души (turntables/fallen.py)
            note, calls = a.fallen_answer(cid, choice, dict(c, st=st), st, row, snap)
        elif choice.startswith("fx:"):
            s = next((x for x in reacts_of(dict(c, st=st)) if "fx:" + x["key"] == choice), None)
            if s is None:
                return {"ok": False, "error": "Этой реакции у героя больше нет."}, 409
            dv = None
            if s.get("die"):
                try:
                    dv = int(request.form.get("d", ""))
                except ValueError:
                    return {"ok": False, "error": f"Впишите, что выпало на {s['die']}."}, 400
                if s["die"] == "hd":
                    s = dict(s, die=f"1к{a.hit_dice_info(c['ch'], st)[0]}")
                many = max(1, min(int(s["up"]), CR.to_int(request.form.get("cnt"), 1) or 1)) if s.get("up") else 1
                if not many <= dv <= many * die_max(s["die"]):
                    return {"ok": False, "error": f"На {many if many > 1 else ''}{s['die'] if many == 1 else s['die'].lstrip('1')} выпадает от {many} до {many * die_max(s['die'])}."}, 400
            if s.get("mark"):          # кости уходят из метки-щита, пустой щит гаснет
                m, spent = M.find(st, s["mark"]), f"{many}к8 щита"
                m["uses"] -= many
                if m["uses"] <= 0:
                    M.remove(st, m["id"])
            if s.get("res") and s["effect"] != "soak":          # soak: сколько забрать из запаса, решит сам урон
                spent, err = a.spend_resource(st, a.char_ctx(c["ch"]), s["res"], s.get("n", 1) * (many if s.get("up") else 1))
                if err:
                    return {"ok": False, "error": err}, 409
            if s.get("slot"):
                lvl = CR.to_int(request.form.get("cnt"), 1) or 1
                if not any(x["level"] == lvl and x["max"] > x["used"] for x in a.tracker_view(c["ch"], st=st)["slots"]):
                    return {"ok": False, "error": f"Свободной ячейки {lvl} круга нет."}, 409
                st["slots_used"][str(lvl)] = st["slots_used"].get(str(lvl), 0) + 1
                s, spent = dict(s, flat=s["slot"] * lvl), f"ячейка {lvl} круга"
            d["foe"] = roll_row["actor"] if roll_row else d.get("by") or ""
            note = fx_apply(s, dv, rd, d, c, st, row, r["target"])
            if isinstance(s.get("give"), list):          # вместе с реакцией возвращается счётчик («Кража удачи»)
                more = []
                SM.give_back(s["give"], st, a.char_ctx(c["ch"]), {}, more, r["target"])
                note = "; ".join([note] + [m.split(": ", 1)[-1].rstrip(".") for m in more])
            if s.get("effect") == "act" or s.get("then"):          # реакция — готовое умение героя: окно «Действие» с ним и с обидчиком в целях
                act = next(x for x in SM.specs(c["calc"], ("act",)) if x["key"] == (s.get("then") or s["act"]))
                note, href = "; ".join(x for x in (note if s.get("then") else "", s.get("say")) if x), url_for("action", cid=cid, actor=r["target"], ty="feature", pick=f"src-feature={act.get('feat') or act['name']}", mech=act["key"], econ="reaction",
                                                         paid=1, t=roll_row["actor"] if roll_row and s.get("aim") != "me" else None, next=url_for("party", cid=cid) + "#combat")
            if s.get("effect") == "strike":
                note, href = "одна атака оружием", url_for("action", cid=cid, actor=r["target"], ty="attack", econ="reaction", paid=1, next=url_for("party", cid=cid) + "#combat")
        elif choice == "bend":
            try:
                d4 = int(request.form.get("d4", ""))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало на к4."}, 400
            if not 1 <= d4 <= 4:
                return {"ok": False, "error": "На к4 выпадает от 1 до 4."}, 400
            spent, err = a.spend_resource(st, a.char_ctx(c["ch"]), "sorcery", BEND_COST)
            if err:
                return {"ok": False, "error": err}, 409
            if rd:
                before = rd["total"]
                rd["total"] -= d4
                rd["bend"] = rd.get("bend", 0) + d4
                miss = not rd.get("crit") and rd.get("ac") is not None and rd["total"] < rd["ac"]
                if miss:
                    rd["hit"] = False
                note = f"Подчинение удачи: −{d4} к броску атаки ({before} → {rd['total']})" + (", стало промахом" if miss else ", всё равно попадание")
            else:
                note = f"Подчинение удачи: −{d4} к броску атаки"
        if choice in SPELL_OF and choice != "counterspell" and ward_notes:
            note = "; ".join([note] + [w.split(": ", 1)[-1] for w in ward_notes])
        if d.get("inst") is not None:
            note = "; ".join(x for x in (note, hurt_answer(cid, d, rd, r["target"], c, st, snap)) if x)
        free = choice.startswith("fx:") and next((x.get("free") for x in reacts_of(c) if "fx:" + x["key"] == choice), None) or not calls
        if row and not free:
            econ = json.loads(row["econ"] or "{}")
            econ["reaction"] = True
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        a.save_char_state(c["ch"]["id"], st)
        if choice == "backlash":
            a.barb_on_rage(cid, c["ch"], why="backlash")      # окно «бросьте к8» (turntables/resources_plus.py)
        if roll_row:
            db.execute("UPDATE attack_rolls SET data = ? WHERE id = ?", (json.dumps(rd, ensure_ascii=False), roll_row["id"]))
        d.update(answer=choice, note=note)
        db.execute("UPDATE reaction_asks SET status = 'answered', data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), rid))
        db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE campaign_id = ? AND target = ? AND status = 'wait'", (cid, r["target"]))      # реакция одна
        said = note[len(name) + 2:] if name and note.startswith(name + ": ") else note          # название уже стоит в кавычках
        a.log_event(cid, f"{c['name']}: " + (f"реакция «{name}»" if calls else f"«{d.get('title') or name}»") + (f" ({spent})" if spent else "") + (f", {said}" if said else ""),
                    kind="action", undo=snap.dump())
        db.commit()
        return {"ok": True, "note": note, "href": href}

    @app.route("/character/<int:chid>/reactions", methods=["POST"])
    @a.login_required
    def reactions_settings(chid):
        """«О каких реакциях спрашивать»: снятые галочки — окна не появляются. Реакций, которых у героя нет, в списке
        не видно — их настройка остаётся прежней: получит герой «Щит» позже, о нём будут спрашивать."""
        ch = a.get_character(chid)
        if not a.sees_all(ch):
            abort(403)
        on = set(request.form.getlist("ask"))
        own, was_off = {k for k, _, _ in owned(ch["calc"])}, set(ch["data"].get("react_off") or [])
        keys = [k for k, _, _ in REACTIONS] + sorted(k for k in own | was_off if k.startswith("fx:"))
        data = dict(ch["data"], react_off=[k for k in keys if (k not in on if k in own else k in was_off)])
        get_db().execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), chid))
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return a.redirect(url_for("character_view", cid=chid) + "#reactions")
