"""Кости хитов в чертах: тратятся и лечат прямо там, где черта срабатывает.

Описание — в данных черты, fx.hd: [{key, name, when, …}]. when:
  dodge       — вместе с действием «Уклонение» («Дварфийская стойкость»): кость + ТЕЛ хитов, не меньше 1;
  cast:<счёт> — при накладывании заклинания через этот счётчик («Искажённая метка»): чётное — столько временных хитов,
                нечётное — столько урона силовым полем случайному существу рядом, а если никого нет — себе;
  rest        — на коротком отдыхе после первой потраченной кости: add — хиты сами («Железный желудок»);
                die и n — особая еда на n участников отдыха, каждому кость сверху («Шеф-повар»).
Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import random

from turntables import combat_rules as CR


def specs(calc, when):
    return [s for s in ((calc or {}).get("fx") or {}).get("hd") or [] if s.get("when") == when]


def for_cast(calc):
    """Черта, которая тратит кость хитов при заклинании: (описание, ключ счётчика) или (None, "")."""
    s = next((s for s in ((calc or {}).get("fx") or {}).get("hd") or [] if str(s.get("when")).startswith("cast:")), None)
    return (s, s["when"][5:]) if s else (None, "")


def spent(dice):
    """Потраченные кости хитов отдыха — без прибавок от черт."""
    return [d for d in dice or [] if d.get("locked") and not d.get("x")]


def install(a):
    app, get_db = a.app, a.get_db

    def view(ch):
        """Для окна действия: {"die", "con", "left", "dodge": название черты, "cast": название, "res": счётчик} или None."""
        cast, res = for_cast(ch["calc"])
        dodge = next(iter(specs(ch["calc"], "dodge")), None)
        if not cast and not dodge:
            return None
        st = a.load_char_state(ch["id"])
        die, con, left, _ = a.hit_dice_info(ch, st)
        pools = [p for p in a.hit_dice_pools(ch, st) if p["left"]]
        return {"die": die, "pools": pools if len(pools) > 1 else None, "con": con, "left": max(0, left), "dodge": dodge["name"] if dodge else "", "cast": cast["name"] if cast else "", "res": res}

    app.jinja_env.globals["feat_hit_dice"] = view

    def chosen(opts, f, way):
        """Какая черта тратит кость в этом действии: (описание, выпавшее) или (None, None) — кость не вписана."""
        if not opts.get("is_pc"):
            return None, None
        calc, kind = opts["ch"]["calc"], f.get("type")
        if kind == "common" and f.get("common") == "dodge" and f.get("hd_dodge", "").strip():
            return next(iter(specs(calc, "dodge")), None), CR.to_int(f.get("hd_dodge"), 0)
        s, res = for_cast(calc)
        if kind == "spell" and s and way and way.get("res") == res and f.get("hd_cast", "").strip():
            return s, CR.to_int(f.get("hd_cast"), 0)
        return None, None

    def picked_die(f):
        """Вид кости у мультикласса: у «Уклонения» и у заклинания в окне свои списки."""
        return CR.to_int(f.get("hd_die_dodge" if f.get("type") == "common" else "hd_die"), 0) or None

    def problems(opts, f, way, st):
        s, v = chosen(opts, f, way)
        if s is None:
            return []
        die, _, left, _ = a.hit_dice_info(opts["ch"], st, picked_die(f))
        if left <= 0:
            return [f"«{s['name']}»: костей хитов не осталось."]
        return [] if 1 <= v <= die else [f"«{s['name']}»: на к{die} выпадает от 1 до {die}."]

    a.hd_problems = problems

    def use(cid, actor_key, opts, f, way, st, ctx, pub, names, snap, notes, gm_notes, mine):
        """Потратить кость и применить: лечение, временные хиты или урон. notes — строки для всех, mine — о самом герое."""
        s, v = chosen(opts, f, way)
        if s is None:
            return
        die = a.hit_die_spend(opts["ch"], st, a.hit_dice_info(opts["ch"], st, picked_die(f))[0])
        head = f"{s['name']}: кость хитов к{die} — выпало {v}"
        if s["when"] == "dodge":
            heal, why = a.hit_die_heal(opts["ch"], st, v, low=1)
            before = a.tracker.hp_str(st, ctx)
            a.tracker.heal(st, ctx, heal, [])
            mine.append(f"{head}, +{heal} хитов{why} ({before} → {a.tracker.hp_str(st, ctx)})")
            return
        if v % 2 == 0:
            a.tracker.apply(st, ctx, a._OpForm(op="temp", n=v), [])
            mine.append(f"{head}, чётное: {v} временных хитов")
            return
        who = f.get("hd_who", "random")
        near = [k for k in names if k != actor_key and alive(cid, k)]
        if who == "random":
            near = [k for k in near if a.combat_row_of(cid, k)[1]] or near          # в бою — его участники, на поле — в 30 фт.
            near = [k for k in near if ((a.field_pair(cid, actor_key, k) or {}).get("ft") or 0) <= 30]
            who = random.choice(near) if near else "self"
        if who not in near:
            a.tracker.apply(st, ctx, a._OpForm(op="damage", n=own_damage(cid, actor_key, v)), mine)
            mine.append(f"{head}, нечётное: рядом никого — урон силовым полем самому герою")
            return
        t_st, t_ctx, save, is_gm, t_pub, t_cb = a.subject_by_key(who, cid, snap)
        n = own_damage(cid, who, v)
        a.tracker.apply(t_st, t_ctx, a._OpForm(op="damage", n=n), gm_notes if is_gm else notes)
        save()
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if t_cb and cb is not None and a.check_defeat(get_db(), cb, t_cb, t_st, t_ctx, n):
            notes.append(f"{t_pub} повержен")
        mine.append(f"{head}, нечётное: {n} урона силовым полем — {t_pub}")

    a.hd_use = use

    def alive(cid, key):
        c = a.combat_creature(key, cid)
        if c is None:
            return False
        subj = a.subject_by_key(key, cid, a.Snapshot())
        return bool(subj) and a.tracker.current_hp(subj[0], subj[1]) != 0

    def own_damage(cid, key, v):
        d = a.target_damage(cid, key, [{"n": v, "dt": "force", "dts": ["force"], "ru": ""}], True)
        return d["total"] if d else v

    # ------------------------------------------------ короткий отдых
    def rest_auto(ch, st, dice):
        """Первая потраченная кость: прибавки, которые черта даёт сама («Железный желудок»). → [(название, хиты)]."""
        if len(spent(dice)) != 1:
            return []
        out = []
        for s in specs(ch["calc"], "rest"):
            if s.get("add") and not any(d.get("x") == s["key"] for d in dice):
                a.tracker.heal(st, a.char_ctx(ch), max(0, int(s["add"])), [])
                dice.append({"x": s["key"], "name": s["name"], "locked": True, "heal": max(0, int(s["add"]))})
                out.append((s["name"], max(0, int(s["add"]))))
        return out

    a.rest_auto = rest_auto

    def rest_food(rid, dice):
        """Особая еда на этом отдыхе: {"key", "name", "die", "who"} — если повар отдыхает с отрядом, герой уже потратил кость
        и ещё не ел, а еда не кончилась. Иначе None."""
        if not spent(dice) or any(d.get("x") == "chef_food" for d in dice):
            return None
        rows = {r["character_id"]: json.loads(r["dice"] or "[]") for r in get_db().execute("SELECT * FROM rest_dice WHERE rest_id = ?", (rid,))}
        cooks = [(c["name"], s) for c in a.load_characters("c.id IN (%s)" % ",".join("?" * len(rows)), tuple(rows)) if c["status"] == "alive"
                 for s in specs(c["calc"], "rest") if s.get("die")] if rows else []
        if not cooks or sum(1 for d in rows.values() if any(x.get("x") == "chef_food" for x in d)) >= sum(int(s["n"]) for _, s in cooks):
            return None
        s = cooks[0][1]
        return {"key": "chef_food", "name": s["name"], "die": int(str(s["die"]).split("к")[1]), "who": ", ".join(n for n, _ in cooks)}

    a.rest_food = rest_food

    def rest_eat(rid, ch, st, dice, v):
        """Герой поел: +1к8 хитов. → (хиты, строка для лога, ошибка)."""
        food = rest_food(rid, dice)
        if food is None:
            return 0, "", "Особая еда — после первой потраченной кости хитов, один раз за отдых."
        if not 1 <= (v or 0) <= food["die"]:
            return 0, "", f"На к{food['die']} выпадает число от 1 до {food['die']}."
        ctx = a.char_ctx(ch)
        before = a.tracker.hp_str(st, ctx)
        a.tracker.heal(st, ctx, v, [])
        a.save_char_state(ch["id"], st)
        dice.append({"x": food["key"], "name": food["name"], "v": v, "locked": True, "heal": v})
        return v, f"{ch['name']}: {food['name']} — +{v} хитов ({before} → {a.tracker.hp_str(st, ctx)})", ""

    a.rest_eat = rest_eat
