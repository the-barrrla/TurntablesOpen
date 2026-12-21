from turntables import ac_effects
"""Трекер состояния: хиты, концентрация, состояния, ячейки, ресурсы, отдых.

Одни и те же правила работают и для персонажей (состояние хранится у персонажа),
и для НПС/врагов в бою (состояние хранится у участника боя).
Каждая операция меняет словарь состояния и возвращает список уведомлений —
их показывают в бою и на листе («проверка концентрации», «упал без сознания» …).
"""
import time

from turntables import fx_hits
from turntables import marks as M

from turntables import dnd_data as D

SAVE_ABILITIES = {a["id"]: a["short"] for a in D.ABILITIES}

# Что помнить в свой ход при состоянии (кратко, своими словами — полные правила в описании состояния)
TURN_HINTS = {
    "blinded": "не видит: его атаки — с помехой, атаки по нему — с преимуществом; проверки, где нужно зрение, проваливаются",
    "charmed": "не может атаковать очаровавшего и вредить ему; у того преимущество на социальные проверки с ним",
    "deafened": "не слышит: проверки, где нужен слух, проваливаются",
    "frightened": "помеха на проверки и атаки, пока виден источник страха; приближаться к нему по своей воле нельзя",
    "grappled": "скорость 0, бонусы к скорости не помогают; вырваться — действием (Атлетика или Акробатика против Атлетики схватившего)",
    "incapacitated": "не может совершать действия и реакции",
    "invisible": "его атаки — с преимуществом, атаки по нему — с помехой; можно пытаться скрыться действием; местоположение могут выдать шум и следы",
    "paralyzed": "недееспособен, не двигается и не говорит; спасброски СИЛ и ЛОВ проваливаются; попадание с 5 фт. — критическое",
    "petrified": "недееспособен, сопротивление всем видам урона; спасброски СИЛ и ЛОВ проваливаются",
    "poisoned": "помеха на атаки и проверки характеристик",
    "prone": "встать — половина скорости; его атаки с помехой; атаки по нему с 5 фт. — с преимуществом, дальше — с помехой",
    "restrained": "скорость 0; его атаки и спасброски ЛОВ — с помехой, атаки по нему — с преимуществом",
    "stunned": "недееспособен, не двигается, говорит с трудом; спасброски СИЛ и ЛОВ проваливаются; атаки по нему — с преимуществом",
    "unconscious": "без сознания: недееспособен, роняет всё из рук, лежит ничком; попадание с 5 фт. — критическое",
}


def default_state():
    return {
        "hp": None,            # None — полные хиты
        "temp": 0,
        "death": {"s": 0, "f": 0},
        "conditions": [],      # [{"key": "prone", "rounds": None | int}]
        "exhaustion": 0,
        "conc": None,          # {"spell": str, "rounds": None | int, "of": None | int — раундов в начале}
        "conc_check": None,    # Сл проверки концентрации, которую нужно сделать
        "conc_check_id": 0,    # метка конкретной проверки (для всплывающего окна)
        "inspiration": False,
        "slots_used": {},      # {"1": 2, "3": 1}
        "pact_used": 0,
        "slots_pick": {},      # какие именно ячейки потрачены: {"1": [2, 0], "pact": [1]}
        "hd_used": 0,
        "resources": [],       # [{"key": str|None, "name": str, "cur": int, "max": int, "reset": "short|long|none"}]
        "coins": {"pp": 0, "gp": 0, "ep": 0, "sp": 0, "cp": 0},
        "roll": None,          # последний записанный бросок для анимаций: {"n": счётчик, "k": death|conc|save, "r": к20, "ok": bool}
        "hit": None,           # последний удар для анимаций: {"n": счётчик, "k": вид, "s": подтип, "t": типы урона, "c": крит, "m": модификатор}
        "prep_open": True,     # можно сменить подготовленные заклинания (R24): True — после долгого отдыха, False — выбор
                               # сделан, "gm" — смену разрешил Мастер
        "marks": [],           # метки со сроком: Уклонение, Помощь, чужие кубики… (turntables/marks.py)
        "toggles": {},         # переключатели атак: {"gwm": True, "ss": True, "reckless": True, "rage": True}
        "form": None,          # облик: «Дикий облик» или «Превращение» (turntables/shapes.py)
    }


def mark_roll(st, kind, roll, ok):
    """Запоминает итог броска, чтобы у всех проигралась анимация успеха или провала (static/fx.js)."""
    n = ((st.get("roll") or {}).get("n") or 0) + 1
    st["roll"] = {"n": n, "k": kind, "r": _int(roll, None, 1, 20), "ok": bool(ok)}


def mark_hit(st, kind, sub="", types="", crit=False, mod=""):
    """Запоминает, чем нанесён удар, чтобы у всех проигралась анимация нужного вида (static/fx.js, fx_hits.py)."""
    n = ((st.get("hit") or {}).get("n") or 0) + 1
    st["hit"] = _clean_hit({"n": n, "k": kind, "s": sub, "t": types, "c": crit, "m": mod})


def _clean_hit(h):
    k = h.get("k") if h.get("k") in tuple(fx_hits.KINDS) else None
    if k is None:
        return None
    types = [t for t in str(h.get("t") or "").split("+") if t in fx_hits.PHYSICAL | fx_hits.MAGIC][:2]
    return {"n": _int(h.get("n"), 0, 0, 10**9), "k": k, "s": fx_hits.clean_id(h.get("s")), "t": "+".join(types),
            "c": bool(h.get("c")), "m": h.get("m") if h.get("m") in tuple(fx_hits.MODS) else ""}


def _int(v, default=None, lo=-9999, hi=9999):
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except (TypeError, ValueError):
        return default


def normalize(raw):
    """Приводит сохранённое состояние к ожидаемому виду (старые и битые данные не ломают трекер)."""
    st = default_state()
    if not isinstance(raw, dict):
        return st
    st["hp"] = _int(raw.get("hp"), None, 0, 9999)
    st["temp"] = _int(raw.get("temp"), 0, 0, 999)
    d = raw.get("death") if isinstance(raw.get("death"), dict) else {}
    st["death"] = {"s": _int(d.get("s"), 0, 0, 3), "f": _int(d.get("f"), 0, 0, 3)}
    r = raw.get("roll")
    if isinstance(r, dict) and r.get("k") in ("death", "conc", "save"):
        st["roll"] = {"n": _int(r.get("n"), 0, 0, 10**9), "k": r["k"], "r": _int(r.get("r"), None, 1, 20), "ok": bool(r.get("ok"))}
    if isinstance(raw.get("hit"), dict):
        st["hit"] = _clean_hit(raw["hit"])
    conds = []
    for c in raw.get("conditions") or []:
        if isinstance(c, dict) and c.get("key") in D.CONDITIONS_BY_ID and all(x["key"] != c["key"] for x in conds):
            item = {"key": c["key"], "rounds": _int(c.get("rounds"), None, 1, 99999)}
            u = c.get("until")
            if isinstance(u, dict) and u.get("when") in ("start", "end") and isinstance(u.get("who"), str):
                item["until"] = {"who": u["who"][:40], "when": u["when"], "skip": _int(u.get("skip"), 0, 0, 1),
                                 "label": str(u.get("label", ""))[:60]}
            sv = c.get("save")
            if isinstance(sv, dict) and sv.get("ab") in SAVE_ABILITIES and sv.get("when") in ("start", "end"):
                item["save"] = {"ab": sv["ab"], "dc": _int(sv.get("dc"), 10, 1, 40), "when": sv["when"]}
            conds.append(item)
    st["conditions"] = conds
    st["ac_effects"] = ac_effects.clean(raw.get("ac_effects", []))
    st["exhaustion"] = _int(raw.get("exhaustion"), 0, 0, 6)
    c = raw.get("conc")
    if isinstance(c, dict) and str(c.get("spell") or "").strip():
        st["conc"] = {"spell": str(c["spell"]).strip()[:80], "rounds": _int(c.get("rounds"), None, 1, 99999),
                      "of": _int(c.get("of"), None, 1, 99999)}      # of — сколько раундов было в начале (нить в трекере)
    st["conc_check"] = _int(raw.get("conc_check"), None, 1, 99)
    st["conc_check_id"] = _int(raw.get("conc_check_id"), 0, 0, 10**15) if st["conc_check"] else 0
    st["inspiration"] = bool(raw.get("inspiration"))
    su = raw.get("slots_used") if isinstance(raw.get("slots_used"), dict) else {}
    st["slots_used"] = {str(k): _int(v, 0, 0, 9) for k, v in su.items() if str(k) in "123456789" and _int(v, 0, 0, 9)}
    st["pact_used"] = _int(raw.get("pact_used"), 0, 0, 9)
    sp = raw.get("slots_pick") if isinstance(raw.get("slots_pick"), dict) else {}
    st["slots_pick"] = {str(k): list(dict.fromkeys(i for i in (_int(x, None, 0, 8) for x in v) if i is not None))
                        for k, v in sp.items() if (str(k) in "123456789" or k == "pact") and isinstance(v, list) and v}
    st["hd_used"] = _int(raw.get("hd_used"), 0, 0, 20)
    res = []
    for r in (raw.get("resources") or [])[:30]:
        if isinstance(r, dict) and str(r.get("name") or "").strip():
            mx = _int(r.get("max"), 1, 0, 999)
            res.append({"key": r.get("key") if isinstance(r.get("key"), str) else None,
                        "name": str(r["name"]).strip()[:60], "max": mx,
                        "cur": _int(r.get("cur"), mx, 0, 999),
                        "reset": r.get("reset") if r.get("reset") in ("short", "long", "none") else "long"})
    st["resources"] = res
    c = raw.get("coins") if isinstance(raw.get("coins"), dict) else {}
    st["coins"] = {k: _int(c.get(k), 0, 0, 10**7) for k in ("pp", "gp", "ep", "sp", "cp")}
    st["prep_open"] = "gm" if raw.get("prep_open") == "gm" else raw.get("prep_open") is not False
    st["marks"] = M.clean(raw.get("marks"))
    tg = raw.get("toggles") if isinstance(raw.get("toggles"), dict) else {}
    st["toggles"] = {k: True for k in ("gwm", "ss", "reckless", "rage") if tg.get(k)}
    f = raw.get("form") if isinstance(raw.get("form"), dict) and raw["form"].get("name") else None
    if f:
        f = dict(f, hp=_int(f.get("hp"), 1, 0, 9999), hp_max=_int(f.get("hp_max"), 1, 1, 9999), ac=_int(f.get("ac"), 10, 0, 40))
    st["form"] = f
    bs = raw.get("bonus_slots") if isinstance(raw.get("bonus_slots"), dict) else {}
    bs = {str(k): _int(v, 0, 0, 9) for k, v in bs.items() if str(k) in "12345" and _int(v, 0, 0, 9)}
    if bs:
        st["bonus_slots"] = bs           # ячейки «Источника магии» сверх обычных — до долгого отдыха
    for k in ("surge_next",):
        if raw.get(k):
            st[k] = True
    if raw.get("form_end"):
        st["form_end"] = _int(raw.get("form_end"), 0, 0, 10**12)
    for k in ("died", "luck_log", "dust", "repose"):      # dust — «Распад» обратил в прах; repose — «Нетленные останки»
        if raw.get(k):
            st[k] = raw[k]
    return st


def slot_mask(used, total, pick):
    """Какие из total ячеек показать потраченными: сначала те, что нажимали, остальные — справа."""
    used = max(0, min(used, total))
    chosen = [i for i in (pick or []) if 0 <= i < total][:used]
    chosen += [i for i in range(total - 1, -1, -1) if i not in chosen][:used - len(chosen)]
    return [i in chosen for i in range(total)]


def _toggle_slot(st, key, idx, used, total):
    """Переключает ячейку idx; возвращает новое число потраченных."""
    mask = slot_mask(used, total, st["slots_pick"].get(key))
    if idx is None or not 0 <= idx < total:
        return used
    mask[idx] = not mask[idx]
    order = [i for i in st["slots_pick"].get(key, []) if 0 <= i < total and mask[i]]
    order += [i for i in range(total) if mask[i] and i not in order]
    st["slots_pick"][key] = order
    return len(order)


DEAD_NO_HEAL = "{name}: лечение на мёртвых не действует. Вернуть к жизни может только воскрешение: «Возрождение» и другие такие заклинания в окне «Действие» или статус «Жив» на листе героя."


class Ctx:
    """Что трекеру нужно знать о существе."""
    def __init__(self, name, hp_max=None, is_pc=True, level=1, con_save=None, war_caster=False,
                 presets=None, slots=None, pact=None, calc=None, dead=False):
        self.calc = calc or {}
        self.dead = dead                  # статус «Погиб»: труп не лечат и не отдыхает — поднять может только воскрешение
        self.name = name
        self.hp_max = hp_max
        self.is_pc = is_pc
        self.level = level
        self.con_save = con_save
        self.war_caster = war_caster
        self.presets = presets or []      # [(key, name, max, reset)]
        self.slots = slots or []          # [кол-во ячеек 1 круга, 2 круга, …]
        self.pact = pact                  # (кол-во, круг) или None


# заклинания, меняющие максимум хитов: метка заклинания с add (turntables/spell_effects.py)
MAXHP_SPELLS = ("aid", "heroes-feast", "harm")


def spell_mark(st, sp):
    return next((m for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") == sp), None)


def drop_spell_mark(st, sp):
    m = spell_mark(st, sp)
    if m:
        st["marks"] = [x for x in st["marks"] if x is not m]
    return m


def max_hp(st, ctx):
    """Максимум хитов с «Подмогой», «Пиром героев» и «Поражением» (не меньше 1)."""
    if not ctx.hp_max:
        return ctx.hp_max
    add = sum(m.get("add") or 0 for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") in MAXHP_SPELLS)
    add += sum(m.get("add") or 0 for m in st.get("marks") or [] if m.get("sp") == "inj-fester")     # гноящаяся рана (таблицы)
    return max(1, ctx.hp_max + add)


def fester(st, ctx, notes):
    """Долгий отдых с гноящейся раной (таблица «Длительные травмы»): максимум хитов −1; дошёл до 0 — смерть."""
    wounds = [m for m in st.get("marks") or [] if m.get("sp") == "inj-fester"]
    if not wounds or not ctx.hp_max:
        return
    m = wounds[0]
    m["add"] = (m.get("add") or 0) - 1
    left = ctx.hp_max + sum(x.get("add") or 0 for x in wounds)
    if left <= 0:
        st["hp"] = 0
        st["death"] = {"s": 0, "f": 3}           # app.save_char_state отметит героя погибшим
        notes.append(f"{ctx.name}: гноящаяся рана — максимум хитов дошёл до 0, персонаж погибает. Если это ошибка, нажмите «Отменить».")
        return
    notes.append(f"{ctx.name}: гноящаяся рана — максимум хитов −1 (теперь {max_hp(st, ctx)}). "
                 "Лечит магия или десять успешных проверок Мудрости (Медицина) Сл 15, по одной в сутки.")


def current_hp(st, ctx):
    mx = max_hp(st, ctx)
    if st["hp"] is None:
        return mx
    return min(st["hp"], mx) if mx else st["hp"]


def heal_block(st):
    """«Леденящее прикосновение»: цель не может восстанавливать хиты (название метки или '')."""
    return "Леденящее прикосновение" if spell_mark(st, "chill-touch") else ""


def death_ward(st, ctx, notes, instant=False):
    """«Защита от смерти»: вместо 0 хитов — 1 (или мгновенная смерть без урона не действует); заклинание кончается."""
    if not drop_spell_mark(st, "death-ward"):
        return False
    notes.append(f"{ctx.name}: «Защита от смерти» — " + ("мгновенная смерть не подействовала" if instant else "хиты опускаются только до 1")
                 + ", заклинание закончилось.")
    return True


def kill(st, ctx, why, notes, dust=False):
    """Смерть без урона («Слово силы: смерть», «Божественное слово») или «Распад» до праха. Возвращает True, если существо
    погибло: «Защита от смерти» мгновенную смерть отменяет (кроме праха после урона)."""
    if not dust and current_hp(st, ctx) and death_ward(st, ctx, notes, instant=True):
        return False
    st["hp"] = 0
    st["form"] = None
    if dust:
        st["dust"] = True
    if ctx.is_pc:            # три провала: сайт отметит героя погибшим (app.save_char_state)
        _remove_condition(st, "unconscious")
        st["death"] = {"s": 0, "f": 3}
    notes.append(f"{ctx.name}: {why}" + (" Если это ошибка, нажмите «Отменить»." if ctx.is_pc else ""))
    _end_conc(st, ctx, "персонаж погиб" if ctx.is_pc else "хиты упали до 0", notes)
    return True


def wake(st, ctx, notes):
    """Хиты стали больше 0 у героя без сознания: приходит в себя, отметки спасбросков стираются."""
    if ctx.is_pc and st["death"] != {"s": 0, "f": 0} or any(c["key"] == "unconscious" for c in st["conditions"]):
        _remove_condition(st, "unconscious")
        st["death"] = {"s": 0, "f": 0}
        notes.append(f"{ctx.name}: приходит в себя ({hp_str(st, ctx)}).")


def has_incap(st):
    return any(D.CONDITIONS_BY_ID[c["key"]]["incap"] for c in st["conditions"])


def _end_conc(st, ctx, why, notes):
    if st["conc"]:
        notes.append(f"{ctx.name}: концентрация на «{st['conc']['spell']}» потеряна: {why}.")
    st["conc"] = None
    st["conc_check"] = None


def _add_condition(st, key, rounds=None, until=None, save=None):
    st["conditions"] = [c for c in st["conditions"] if c["key"] != key] if until or rounds or save else st["conditions"]
    if not any(c["key"] == key for c in st["conditions"]):
        item = {"key": key, "rounds": rounds}
        if until:
            item["until"] = until
        if save:
            item["save"] = save
        st["conditions"].append(item)


def save_label(sv):
    return f"спасбросок {SAVE_ABILITIES[sv['ab']]} Сл {sv['dc']} в {'начале' if sv['when'] == 'start' else 'конце'} хода"


def immune_by_spell(st, key):
    """Иммунитет к состоянию от заклинания («Героизм» — к испугу, «Пир героев» — к испугу и отравлению): название или ''."""
    m = next((x for x in st.get("marks") or [] if x["k"] == "spell" and key in (x.get("ci") or "").split(",")), None)
    return (m.get("t") or "").split(":")[0] if m else ""


def add_condition(st, ctx, key, rounds, until, notes, save=None):
    """Наложить состояние (из окна «Действие»). Недееспособность обрывает концентрацию.
    save = {"ab", "dc", "when"} — повторный спасбросок в начале/конце каждого хода цели, успех снимает состояние."""
    if key not in D.CONDITIONS_BY_ID:
        return
    imm = immune_by_spell(st, key)
    if imm:
        notes.append(f"{ctx.name}: иммунитет к состоянию «{D.CONDITIONS_BY_ID[key]['name'].lower()}» («{imm}»).")
        return
    _add_condition(st, key, rounds, until, save)
    tail = f" ({rounds} р.)" if rounds else (f" ({until['label']})" if until and until.get("label") else "")
    if save:
        tail += f"; {save_label(save)}"
    notes.append(f"{ctx.name}: {D.CONDITIONS_BY_ID[key]['name'].lower()}{tail}.")
    if D.CONDITIONS_BY_ID[key]["incap"]:
        _end_conc(st, ctx, f"состояние «{D.CONDITIONS_BY_ID[key]['name'].lower()}»", notes)


def turn_event(st, ctx, who, when, notes):
    """Начало или конец чьего-то хода: снимаем эффекты «до начала/конца следующего хода»."""
    ac_effects.tick(st, who, when)
    for m in M.turn_event(st, who, when):
        notes.append(f"{ctx.name}: закончилось «{m.get('t') or M.KINDS[m['k']]}».")
        if m["k"] == "ready" and m.get("spell") and (st["conc"] or {}).get("spell", "").lower() == m["spell"].lower():
            _end_conc(st, ctx, f"подготовленное заклинание «{m['spell']}» так и не сработало", notes)      # (1.5)
    keep = []
    for c in st["conditions"]:
        u = c.get("until")
        if u and u["who"] == who and u["when"] == when:
            if u.get("skip"):
                u["skip"] -= 1
            else:
                notes.append(f"{ctx.name}: закончилось «{D.CONDITIONS_BY_ID[c['key']]['name']}».")
                continue
        keep.append(c)
    st["conditions"] = keep


def turn_hints(st, ctx, when):
    """Что напомнить в начале (when="start") или в конце ("end") хода существа.
    Возвращает {"hints": [строки], "private": [строки только владельцу и Мастеру], "death": bool,
    "saves": [(ключ состояния, {"ab", "dc", "when"})]} — спасброски, которые нужно сделать сейчас."""
    out = {"hints": [], "private": [], "death": False, "saves": []}
    hp = current_hp(st, ctx)
    if ctx.is_pc and ctx.dead:          # погибший не ходит: ни спасбросков, ни напоминаний
        return out
    down = ctx.is_pc and hp == 0
    if when == "start":
        if down and st["death"]["f"] < 3 and st["death"]["s"] < 3:
            out["death"] = True
            out["hints"].append("0 хитов: спасбросок от смерти, к20 без модификатора характеристики. 10+ даёт успех, 1 даёт два провала, "
                                "20 поднимает с 1 хитом. Три успеха стабилизируют, три провала означают смерть.")
        elif down and st["death"]["s"] >= 3:
            out["hints"].append("Стабилизирован: без сознания, спасброски от смерти не нужны. Через 1к4 часа придёт в себя с 1 хитом.")
        for c in st["conditions"]:
            if c["key"] == "unconscious" and down:
                continue
            cd = D.CONDITIONS_BY_ID[c["key"]]
            tail = ""
            if c.get("rounds") == 1:
                tail = " (последний раунд)"
            elif c.get("rounds"):
                tail = f" (ещё {c['rounds']} р.)"
            elif (c.get("until") or {}).get("label"):
                tail = f" ({c['until']['label']})"
            out["hints"].append(f"«{cd['name']}»{tail}: {TURN_HINTS.get(c['key'], cd['desc'])}.")
        if st["conc"]:
            r = st["conc"]["rounds"]
            out["hints"].append(f"Концентрация на «{st['conc']['spell']}»" + (f" (осталось {r} р.)" if r else "")
                                + ". При уроне спасбросок ТЕЛ.")
        if st["exhaustion"]:
            eff = "; ".join(D.EXHAUSTION[i].lower() for i in range(1, st["exhaustion"] + 1))
            out["hints"].append(f"Истощение {st['exhaustion']}: {eff}.")
        if ctx.is_pc and st["inspiration"] and not down:
            out["private"].append("Есть вдохновение: можно потратить на преимущество в одном броске.")
        for m in st.get("marks") or []:          # заклинания на существе: «Маяк надежды», «Аура живучести»…
            if m["k"] == "spell" and m.get("note"):
                out["hints"].append(f"«{(m.get('t') or '').split(':')[0]}»: {m['note']}")
            elif M.from_table(m) and m.get("note"):          # травмы и безумие из таблиц: «перед действием — спасбросок ТЕЛ»
                out["hints"].append(m["note"])
    for c in st["conditions"]:
        sv = c.get("save")
        if sv and sv["when"] == when:
            out["saves"].append((c["key"], sv))
            out["hints"].append(f"В {'начале' if when == 'start' else 'конце'} хода: спасбросок {SAVE_ABILITIES[sv['ab']]} "
                                f"Сл {sv['dc']} против «{D.CONDITIONS_BY_ID[c['key']]['name']}», успех снимает состояние.")
    return out


def _remove_condition(st, key):
    st["conditions"] = [c for c in st["conditions"] if c["key"] != key]


def sync_resources(st, ctx):
    """Максимум ресурсов класса пересчитывается по уровню; свои ресурсы — как задал игрок."""
    pm = {p[0]: p for p in ctx.presets}
    for r in st["resources"]:
        if r["key"] in pm:
            r["max"] = pm[r["key"]][2]
            r["name"] = pm[r["key"]][1]
            r["reset"] = pm[r["key"]][3]
        r["cur"] = max(0, min(r["cur"], r["max"]))


def table_damage(st, ctx, notes):
    """Урон и безумие из таблиц: «урон приводит в чувство» снимает оцепенение, «от урона — спасбросок МДР Сл 15»."""
    wake = [m for m in st.get("marks") or [] if m.get("sp") == "mad-wake"]
    if wake:
        st["marks"] = [m for m in st["marks"] if m.get("sp") != "mad-wake"]
        M.drop_linked(st, wake)
        notes.append(f"{ctx.name}: урон приводит в чувство — безумие отступило.")
    if any(m.get("sp") == "mad-confuse" for m in st.get("marks") or []):
        notes.append(f"{ctx.name}: безумие — спасбросок Мудрости Сл 15; провал — минуту ведёт себя как под «Смятением».")


def damage(st, ctx, n, notes):
    if n <= 0:
        return
    if drop_spell_mark(st, "sleep") and any(c["key"] == "unconscious" for c in st["conditions"]) and (current_hp(st, ctx) or 1) > 0:
        _remove_condition(st, "unconscious")         # «Усыпление»: урон будит
        notes.append(f"{ctx.name}: урон будит — «Усыпление» закончилось.")
    table_damage(st, ctx, notes)
    absorbed = min(st["temp"], n)
    st["temp"] -= absorbed
    rest = n - absorbed
    form = st.get("form")
    if form and rest > 0:               # «Дикий облик» или «Превращение»: сначала хиты формы, излишек — существу
        take = min(int(form.get("hp") or 0), rest)
        form["hp"] = int(form.get("hp") or 0) - take
        rest -= take
        if form["hp"] <= 0:
            st["form"] = None
            st["form_end"] = int(time.time())
            notes.append(f"{ctx.name}: форма «{form.get('name')}» спала" + (f", {rest} урона переходят на {ctx.name}" if rest else ""))
    cur = current_hp(st, ctx)
    if cur is not None and rest > 0:
        if cur == 0 and ctx.is_pc:
            if st["death"]["s"] >= 3 and st["death"]["f"] < 3:
                st["death"] = {"s": 0, "f": 0}
                notes.append(f"{ctx.name}: урон прерывает стабилизацию.")
            st["death"]["f"] = min(3, st["death"]["f"] + 1)
            notes.append(f"{ctx.name}: урон при 0 хитов даёт провал спасброска от смерти ({st['death']['f']}/3)."
                         " Если это был критический удар, отметьте ещё один провал.")
            if st["death"]["f"] >= 3:
                notes.append(f"{ctx.name}: три провала, персонаж погибает.")
        else:
            new = cur - rest
            if new <= 0 and cur > 0 and death_ward(st, ctx, notes):
                new = 1
            if new <= 0:
                st["hp"] = 0
                if ctx.hp_max and -new >= max_hp(st, ctx):
                    if ctx.is_pc:       # мгновенная смерть: три провала — сайт отметит героя погибшим (app.save_char_state)
                        _remove_condition(st, "unconscious")
                        st["death"] = {"s": 0, "f": 3}
                        notes.append(f"{ctx.name}: оставшийся урон ({-new}) не меньше максимума хитов — мгновенная смерть,"
                                     " персонаж погибает. Если это ошибка, нажмите «Отменить».")
                        _end_conc(st, ctx, "персонаж погиб", notes)
                        return
                    notes.append(f"{ctx.name}: оставшийся урон ({-new}) не меньше максимума хитов. По правилам это мгновенная смерть.")
                if ctx.is_pc:
                    _add_condition(st, "unconscious")
                    st["death"] = {"s": 0, "f": 0}
                    notes.append(f"{ctx.name}: хиты упали до 0. Без сознания, начинаются спасброски от смерти.")
                else:
                    notes.append(f"{ctx.name}: хиты упали до 0.")
                _end_conc(st, ctx, "хиты упали до 0", notes)
                return
            st["hp"] = new
    if st["conc"]:
        dc = max(10, n // 2)
        st["conc_check"] = max(dc, st["conc_check"] or 0)
        st["conc_check_id"] = int(time.time() * 1000)
        notes.append(f"{ctx.name}: получен урон {n}. Спасбросок Телосложения Сл {st['conc_check']}, "
                     f"чтобы сохранить концентрацию на «{st['conc']['spell']}».")


def heal(st, ctx, n, notes):
    cur = current_hp(st, ctx)
    if ctx.dead and n > 0:
        notes.append(DEAD_NO_HEAL.format(name=ctx.name))
        return
    if n > 0 and heal_block(st):
        notes.append(f"{ctx.name}: «{heal_block(st)}» — хиты не восстанавливаются до начала следующего хода заклинателя.")
        return
    if st.get("form") and n > 0:        # лечение в облике — хитам формы
        f = st["form"]
        f["hp"] = min(int(f.get("hp_max") or 0), int(f.get("hp") or 0) + n)
        return
    if n <= 0 or cur is None:
        return
    mx = max_hp(st, ctx)
    new = min(mx, cur + n) if mx else cur + n
    if cur == 0 and new > 0:
        _remove_condition(st, "unconscious")
        st["death"] = {"s": 0, "f": 0}
        notes.append(f"{ctx.name}: приходит в себя ({new} хитов).")
    st["hp"] = None if mx and new >= mx else new


def revive(st, ctx, notes, full=False):
    """Воскрешение (статус «Жив» от Мастера или заклинание): павший встаёт с 1 хитом — или с полными («Воскрешение»),
    отметки спасбросков стираются."""
    down = current_hp(st, ctx) == 0
    if down or full:
        _remove_condition(st, "unconscious")
        st["death"] = {"s": 0, "f": 0}
        st["hp"] = None if full or max_hp(st, ctx) == 1 else 1
    st.pop("dust", None)
    st.pop("repose", None)
    notes.append(f"{ctx.name} возвращается к жизни{' с полными хитами' if full else ' с 1 хитом' if down else ''}.")


def set_hp(st, ctx, n, notes):
    cur = current_hp(st, ctx)
    if cur is None:
        st["hp"] = max(0, n)
    elif n < cur:
        damage(st, ctx, cur - n, notes)
    elif n > cur:
        heal(st, ctx, n - cur, notes)


def set_effects(st, ctx, conds, exhaustion, notes):
    """Заменяет набор состояний. Состояния с недееспособностью обрывают концентрацию.
    У оставшихся состояний сохраняются «до начала/конца хода» и повторный спасбросок (если длительность не меняли)."""
    prev = {c["key"]: c for c in st["conditions"]}
    before = set(prev)
    st["conditions"] = []
    for key, rounds in conds:
        if key in D.CONDITIONS_BY_ID:
            old = prev.get(key)
            if old and old.get("rounds") == rounds:
                st["conditions"].append(dict(old))
            else:
                _add_condition(st, key, rounds, None, (old or {}).get("save"))
    after = {c["key"] for c in st["conditions"]}
    for key in after - before:
        notes.append(f"{ctx.name}: {D.CONDITIONS_BY_ID[key]['name'].lower()}.")
    for key in before - after:
        notes.append(f"{ctx.name}: больше не {D.CONDITIONS_BY_ID[key]['name'].lower()}.")
    if exhaustion is not None and exhaustion != st["exhaustion"]:
        st["exhaustion"] = exhaustion
        notes.append(f"{ctx.name}: истощение {exhaustion} ({D.EXHAUSTION[exhaustion].lower()}).")
    if has_incap(st):
        incap = next(D.CONDITIONS_BY_ID[c["key"]]["name"].lower() for c in st["conditions"]
                     if D.CONDITIONS_BY_ID[c["key"]]["incap"])
        _end_conc(st, ctx, f"состояние «{incap}»", notes)


def start_concentration(st, ctx, spell, rounds, notes):
    spell = (spell or "").strip()[:80]
    if not spell:
        return
    if has_incap(st):
        notes.append(f"{ctx.name}: нельзя концентрироваться, пока недееспособен.")
        return
    if st["conc"]:
        notes.append(f"{ctx.name}: концентрация на «{st['conc']['spell']}» прервана, начата новая.")
    st["conc"] = {"spell": spell, "rounds": rounds, "of": rounds}
    st["conc_check"] = None


def restore_suppressed(st, ctx, m, notes, elapsed=None):
    """«Умиротворение» кончилось: подавленные очарование и испуг возвращаются, если их срок не вышел.
    m["cs"] — «ключ:раундов» через запятую (пусто — без срока); elapsed — сколько раундов прошло."""
    if elapsed is None:
        elapsed = max(0, 10 - (m.get("rounds") or 0))
    back = []
    for part in (m.get("cs") or "").split(","):
        key, _, rounds = part.partition(":")
        if key not in D.CONDITIONS_BY_ID:
            continue
        left = int(rounds) - elapsed if rounds.isdigit() else None
        if left is not None and left <= 0:
            continue
        _add_condition(st, key, left)
        back.append(D.CONDITIONS_BY_ID[key]["name"].lower())
    if back:
        notes.append(f"{ctx.name}: подавленное «Умиротворением» вернулось — {', '.join(back)}.")


def tick_round(st, ctx, notes):
    """Новый раунд боя: уменьшаем длительности и снимаем истёкшие эффекты."""
    ac_effects.tick(st)
    for m in M.tick_round(st):
        notes.append(f"{ctx.name}: закончилось «{(m.get('t') or M.KINDS[m['k']]).split(':')[0]}».")
        if m["k"] == "rage":
            st["toggles"].pop("rage", None)
        if m.get("cs"):
            restore_suppressed(st, ctx, m, notes, elapsed=10)
        if m.get("sp") == "sleep" and any(c["key"] == "unconscious" for c in st["conditions"]) and current_hp(st, ctx) != 0:
            _remove_condition(st, "unconscious")
    keep = []
    for c in st["conditions"]:
        if c["rounds"] is not None:
            c["rounds"] -= 1
            if c["rounds"] <= 0:
                notes.append(f"{ctx.name}: закончилось «{D.CONDITIONS_BY_ID[c['key']]['name']}».")
                continue
        keep.append(c)
    st["conditions"] = keep
    if st["conc"] and st["conc"]["rounds"] is not None:
        st["conc"]["rounds"] -= 1
        if st["conc"]["rounds"] <= 0:
            notes.append(f"{ctx.name}: закончилась длительность «{st['conc']['spell']}», концентрация снята.")
            st["conc"] = None
            st["conc_check"] = None


def short_rest(st, ctx, notes):
    sync_resources(st, ctx)
    for effect in st.get('ac_effects',[]):
        if effect.get('rounds'): effect['rounds']=max(0,effect['rounds']-600)
    st['ac_effects']=[e for e in st.get('ac_effects',[]) if not e.get('until') and (e.get('rounds') or ac_effects.SPECS[e['key']][2]==0)]
    if (ctx.calc.get('race') or {}).get('id')=='isetsu': ac_effects.add(st,'brittle-shell')
    for r in st["resources"]:
        if r["reset"] == "short":
            r["cur"] = r["max"]
        elif r.get("key") == "power_surge" and r["cur"] == 0:
            r["cur"] = 1
    st["pact_used"] = 0
    st["slots_pick"].pop("pact", None)
    M.end_rest(st, 60)
    notes.append(f"{ctx.name}: короткий отдых. Восстановлены ресурсы короткого отдыха"
                 + (" и ячейки договора" if ctx.pact else "") + ".")


def long_rest(st, ctx, notes):
    if ctx.dead:
        notes.append(f"{ctx.name}: погибшего отдых не восстанавливает.")
        return
    sync_resources(st, ctx)
    st["hp"] = None
    st['ac_effects'] = [e for e in st.get('ac_effects',[]) if e['key'].startswith('manikin-')]
    if (ctx.calc.get('race') or {}).get('id')=='isetsu': ac_effects.add(st,'brittle-shell')
    st["temp"] = 0
    st["death"] = {"s": 0, "f": 0}
    _remove_condition(st, "unconscious")
    st["slots_used"] = {}
    st.pop("bonus_slots", None)
    st["pact_used"] = 0
    st["slots_pick"] = {}
    st["hd_used"] = max(0, st["hd_used"] - max(1, ctx.level // 2))
    for r in st["resources"]:
        if r.get("key") == "power_surge":
            r["cur"] = min(1, r["max"])
        elif r["reset"] in ("short", "long"):
            r["cur"] = r["max"]
    had_exhaustion = st["exhaustion"] > 0
    if had_exhaustion:
        st["exhaustion"] -= 1
    st["conc"] = None
    st["conc_check"] = None
    st["prep_open"] = True
    M.end_rest(st, 8 * 60)
    st["toggles"] = {}
    fester(st, ctx, notes)
    notes.append(f"{ctx.name}: долгий отдых. Хиты, ячейки и ресурсы восстановлены, "
                 f"возвращено костей хитов: {max(1, ctx.level // 2)}"
                 + (", истощение −1" if had_exhaustion else "")
                 + ("; можно сменить подготовленные заклинания" if ctx.calc.get("prep") else "") + ".")


def hp_str(st, ctx):
    hp = current_hp(st, ctx)
    out = f"{hp if hp is not None else '?'}/{max_hp(st, ctx) or '?'}"
    return out + (f" (+{st['temp']} врем.)" if st["temp"] else "")


def check_str(form):
    """«выпало 13 (+1) = 14» — если при проверке ввели значение кубика."""
    roll, total = form.get("roll"), form.get("total")
    if roll not in (None, "") and total not in (None, ""):
        return f": выпало {roll}, итог {total}"
    return ""


def apply(st, ctx, form, notes):
    """Выполняет операцию трекера. form — словарь-подобный объект (request.form).
    В notes первой строкой попадает описание действия для лога, дальше — последствия."""
    op = form.get("op", "")
    n = _int(form.get("n"), 0, 0, 9999)
    name = ctx.name
    main = []                     # описание самого действия
    after = []                    # последствия (проверка концентрации, 0 хитов …)
    if op == "damage":
        damage(st, ctx, n, after)
        main.append(f"{name}: получает {n} урона → хиты {hp_str(st, ctx)}")
    elif op in ("heal", "set_hp") and ctx.dead and (op == "heal" or n > (current_hp(st, ctx) or 0)):
        main.append(DEAD_NO_HEAL.format(name=name))       # труп не лечат: поднимает только воскрешение
    elif op == "heal" and n > 0 and heal_block(st):
        heal(st, ctx, n, main)
    elif op == "heal":
        heal(st, ctx, n, after)
        main.append(f"{name}: восстанавливает {n} хитов → {hp_str(st, ctx)}")
    elif op == "temp":
        st["temp"] = max(st["temp"], n) if form.get("mode") != "set" else n
        main.append(f"{name}: временные хиты {st['temp']}")
    elif op == "set_hp":
        set_hp(st, ctx, n, after)
        main.append(f"{name}: хиты установлены → {hp_str(st, ctx)}")
    elif op == "death" and (st["death"]["f"] >= 3 or ctx.dead):
        pass        # погиб: отметки спасбросков больше не меняются (иначе «три успеха» его стабилизируют); ошибку исправляет «Отменить»
    elif op == "death":
        kind = "s" if form.get("kind") == "s" else "f"
        st["death"][kind] = _int(form.get("value"), 0, 0, 3)
        main.append(f"{name}: спасброски от смерти, успехов {st['death']['s']}, провалов {st['death']['f']}")
        if st["death"]["s"] >= 3:
            after.append(f"{name}: три успеха, состояние стабилизировано. Без лечения через 1к4 часа приходит в себя с 1 хитом.")
        if st["death"]["f"] >= 3:
            after.append(f"{name}: три провала, персонаж погибает.")
    elif op == "death_roll":
        roll = _int(form.get("roll"), None, 1, 20)
        bonus = _int(form.get("bonus"), 0, -20, 20)   # «Алмазная душа», Благословение, аура паладина рядом…
        if roll is not None and current_hp(st, ctx) == 0 and st["death"]["f"] < 3 and not ctx.dead:     # погибший не бросает: 20 его не поднимет
            # 1 и 20 — по выпавшему на кубике; остальное — по сумме с бонусом
            got = f"{roll} {'+' if bonus > 0 else '−'} {abs(bonus)} = {roll + bonus}" if bonus else str(roll)
            mark_roll(st, "death", roll, roll == 20 or (roll != 1 and roll + bonus >= 10))
            if roll == 20:
                heal(st, ctx, 1, after)
                main.append(f"{name}: спасбросок от смерти, выпало 20! Приходит в себя с 1 хитом")
            else:
                if roll == 1:
                    st["death"]["f"] = min(3, st["death"]["f"] + 2)
                    res = "1: два провала"
                elif roll + bonus < 10:
                    st["death"]["f"] = min(3, st["death"]["f"] + 1)
                    res = f"{got}: провал"
                else:
                    st["death"]["s"] = min(3, st["death"]["s"] + 1)
                    res = f"{got}: успех"
                main.append(f"{name}: спасбросок от смерти, выпало {res} (успехов {st['death']['s']}, провалов {st['death']['f']})")
                if st["death"]["s"] >= 3:
                    after.append(f"{name}: три успеха, состояние стабилизировано. Без лечения через 1к4 часа приходит в себя с 1 хитом.")
                if st["death"]["f"] >= 3:
                    after.append(f"{name}: три провала, персонаж погибает.")
    elif op == 'ac_add':
        key=form.get('ac_key')
        if key in ac_effects.SPECS:
            ac_effects.add(st,key,value=_int(form.get('value'),0,-20,30),label=form.get('label',''),
                           rounds=_int(form.get('rounds'),None,0,99999))
            main.append(f"{name}: включён эффект КД «{ac_effects.SPECS[key][0]}»")
    elif op == 'ac_remove':
        idx=_int(form.get('idx'),-1)
        if 0 <= idx < len(st.get('ac_effects',[])):
            effect=st['ac_effects'].pop(idx)
            main.append(f"{name}: завершён эффект КД «{effect['label']}»")
    elif op == "effects":
        conds = [(k, _int(form.get(f"cond_rounds_{k}"), None, 1, 99999)) for k in form.getlist("cond")]
        set_effects(st, ctx, conds, _int(form.get("exhaustion"), st["exhaustion"], 0, 6), after)
        if not after:
            main.append(f"{name}: состояния без изменений")
    elif op == "cond_remove":
        set_effects(st, ctx, [(c["key"], c["rounds"]) for c in st["conditions"] if c["key"] != form.get("key")],
                    None, after)
    elif op == "exhaustion":
        set_effects(st, ctx, [(c["key"], c["rounds"]) for c in st["conditions"]],
                    _int(form.get("value"), 0, 0, 6), after)
    elif op == "conc_start":
        start_concentration(st, ctx, form.get("spell"), _int(form.get("rounds"), None, 1, 99999), after)
        if st["conc"]:
            main.append(f"{name}: начинает концентрацию на «{st['conc']['spell']}»"
                        + (f" ({st['conc']['rounds']} р.)" if st["conc"]["rounds"] else ""))
    elif op == "conc_end":
        if st["conc"]:
            main.append(f"{name}: концентрация на «{st['conc']['spell']}» завершена")
        st["conc"] = None
        st["conc_check"] = None
    elif op == "conc_ok":
        if st["conc_check"]:
            mark_roll(st, "conc", form.get("roll"), True)
            main.append(f"{name}: проверка концентрации Сл {st['conc_check']} пройдена{check_str(form)}")
        st["conc_check"] = None
    elif op == "conc_fail":
        dc = st["conc_check"]
        if dc:
            mark_roll(st, "conc", form.get("roll"), False)
        _end_conc(st, ctx, f"провал проверки Сл {dc}{check_str(form)}" if dc else "провал проверки", after)
    elif op == "inspiration":
        st["inspiration"] = not st["inspiration"]
        main.append(f"{name}: {'получает вдохновение' if st['inspiration'] else 'тратит вдохновение'}")
    elif op == "slot":
        lvl = str(_int(form.get("level"), 0, 1, 9))
        before = st["slots_used"].get(lvl, 0)
        total = ctx.slots[int(lvl) - 1] if int(lvl) <= len(ctx.slots) else 0
        if form.get("idx") is not None and total:
            st["slots_used"][lvl] = _toggle_slot(st, lvl, _int(form.get("idx")), before, total)
        else:
            st["slots_used"][lvl] = _int(form.get("used"), 0, 0, 9)
            total = total or st["slots_used"][lvl]
        verb = "тратит" if st["slots_used"][lvl] > before else "возвращает"
        main.append(f"{name}: {verb} ячейку {lvl} круга → осталось {max(0, total - st['slots_used'][lvl])}/{total}")
    elif op == "pact":
        before = st["pact_used"]
        total = ctx.pact[0] if ctx.pact else 0
        if form.get("idx") is not None and total:
            st["pact_used"] = _toggle_slot(st, "pact", _int(form.get("idx")), before, total)
        else:
            st["pact_used"] = _int(form.get("used"), 0, 0, 9)
            total = total or st["pact_used"]
        main.append(f"{name}: {'тратит' if st['pact_used'] > before else 'возвращает'} ячейку договора → "
                    f"осталось {max(0, total - st['pact_used'])}/{total}")
    elif op == "hd":
        before = st["hd_used"]
        st["hd_used"] = _int(form.get("used"), 0, 0, ctx.level)
        main.append(f"{name}: {'тратит' if st['hd_used'] > before else 'возвращает'} кость хитов → "
                    f"осталось {ctx.level - st['hd_used']}/{ctx.level}")
    elif op == "res_add":
        rname = (form.get("name") or "").strip()[:60]
        if rname:
            mx = _int(form.get("max"), 1, 1, 999)
            st["resources"].append({"key": None, "name": rname, "max": mx, "cur": mx,
                                    "reset": form.get("reset") if form.get("reset") in ("short", "long", "none") else "long"})
            main.append(f"{name}: новый ресурс «{rname}» ({mx})")
    elif op == "res_presets":
        have = {r["key"] for r in st["resources"]}
        added = []
        for key, rname, mx, reset in ctx.presets:
            if key not in have:
                st["resources"].append({"key": key, "name": rname, "max": mx, "cur": mx, "reset": reset})
                added.append(rname)
        if added:
            main.append(f"{name} получает ресурсы класса: {', '.join(added)}")
    elif op == "res_set":
        i = _int(form.get("idx"), -1, -1, 99)
        if 0 <= i < len(st["resources"]):
            r = st["resources"][i]
            before = r["cur"]
            r["cur"] = _int(form.get("cur"), 0, 0, r["max"])
            main.append(f"{name}: «{r['name']}» {'−' if r['cur'] < before else '+'}{abs(r['cur'] - before)} → {r['cur']}/{r['max']}")
    elif op == "res_remove":
        i = _int(form.get("idx"), -1, -1, 99)
        if 0 <= i < len(st["resources"]):
            main.append(f"{name}: ресурс «{st['resources'][i]['name']}» убран")
            st["resources"].pop(i)
    elif op == "short_rest":
        short_rest(st, ctx, after)
    elif op == "long_rest":
        long_rest(st, ctx, after)
    sync_resources(st, ctx)
    notes.extend(main + after)
    return st
