from turntables import ac_effects
"""Трекер состояния: хиты, концентрация, состояния, ячейки, ресурсы, отдых.

Одни и те же правила работают и для персонажей (состояние хранится у персонажа),
и для НПС/врагов в бою (состояние хранится у участника боя).
Каждая операция меняет словарь состояния и возвращает список уведомлений —
их показывают в бою и на листе («проверка концентрации», «упал без сознания» …).
"""
import os
import sys
import time

from turntables import downtime_rules
from turntables import fx_hits
from turntables import contagion, marks as M
from turntables import food_rules
from turntables import multiclass as MC
from turntables import race_copy
from turntables.rest_sets import ELIXIRS
from turntables import rule_nums as RN
from turntables import table_seen

from turntables import dnd_data as D

SAVE_ABILITIES = {a["id"]: a["short"] for a in D.ABILITIES}
WAIT_DICE = {"limited_wish": 4, "necrotic_husk": 4}          # умение возвращается через столько долгих отдыхов, сколько выпадет на к4

# Броски, которые делают после долгого отдыха и тратят по одному в течение дня: {счётчик: (кость, название, как назвать выпавшее)}
DAILY = {"portent": (20, "Знамение", str), "elixir": (6, "Эликсир", ELIXIRS.get)}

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
        "exh_chase": 0,        # сколько из них — от погони: эти уровни снимает и короткий отдых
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
        "lodging": None,       # оплаченный ночлег: {"night": последняя ночь, "n": ночей подряд, "level"} (turntables/lodging.py)
        "works": [],           # начатое в простое: ремесло, свиток, учёба, прерванные дела (turntables/downtime.py)
        "marks": [],           # метки со сроком: Уклонение, Помощь, чужие кубики… (turntables/marks.py)
        "toggles": {},         # переключатели атак: {"gwm": True, "ss": True, "reckless": True, "rage": True}
        "waits": {},           # умения, которые возвращаются через 1к4 долгих отдыха: {счётчик: сколько отдыхов осталось; 0 — игрок ещё не вписал бросок}
        "daily": {},           # броски на день: {"portent": [[14, 0], [3, 1]]} — выпало и потрачено ли (в бою — в какой ход); до долгого отдыха
        "form": None,          # облик: «Дикий облик» или «Превращение» (turntables/shapes.py)
        "inj": [],             # длительные травмы: что ждёт решения или броска (turntables/injuries.py)
        "inj_cb": 0,           # в каком бою травма уже получена (настройка «Одна за бой»)
        "shock": [],           # массивный урон ждёт броска: [{"id", "n": урон, "max": от чего порог, "stage": save|table}] (wounds.py)
    }


def mark_roll(st, kind, roll, ok):
    """Запоминает итог броска, чтобы у всех проигралась анимация успеха или провала (static/fx.js)."""
    n = ((st.get("roll") or {}).get("n") or 0) + 1
    st["roll"] = {"n": n, "k": kind, "r": _int(roll, None, 1, 20), "ok": bool(ok)}


def mark_hit(st, kind, sub="", types="", crit=False, mod=""):
    """Запоминает, чем нанесён удар, чтобы у всех проигралась анимация нужного вида (static/fx.js, fx_hits.py)."""
    n = ((st.get("hit") or {}).get("n") or 0) + 1
    st["hit"] = _clean_hit({"n": n, "k": kind, "s": sub, "t": types, "c": crit, "m": mod})
    if mod == "v":                       # уязвимость «до первого такого урона» («Изнуряющий шквал») сработала
        for m in [m for m in st.get("marks") or [] if m.get("vul") and m.get("uses") and set(str(m.get("dt") or "").split("+")) & set(str(types).split("+"))]:
            st["marks"] = [x for x in st["marks"] if not (x.get("sp") == m.get("sp") and x.get("src") == m.get("src"))]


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
                                 "label": str(u.get("label", ""))[:75]}
            sv = c.get("save")
            if isinstance(sv, dict) and sv.get("ab") in SAVE_ABILITIES and sv.get("when") in SAVE_WHEN:
                item["save"] = {"ab": sv["ab"], "dc": _int(sv.get("dc"), 10, 1, 40), "when": sv["when"]}
            if c.get("brk") in ("harm", "cast"):
                item.update(brk=c["brk"], by=str(c.get("by") or "")[:75])
            ln = c.get("conc")          # состояние держит чья-то концентрация (turntables/conc_holds.py)
            if isinstance(ln, dict) and isinstance(ln.get("src"), str) and str(ln.get("spell") or "").strip():
                item["conc"] = {"src": ln["src"][:40], "spell": str(ln["spell"]).strip()[:100]}
                if ln.get("id"):
                    item["conc"]["id"] = str(ln["id"])[:16]
                if ln.get("last"):
                    item["conc"]["last"] = 1
            conds.append(item)
    st["conditions"] = conds
    st["ac_effects"] = ac_effects.clean(raw.get("ac_effects", []))
    st["exhaustion"] = _int(raw.get("exhaustion"), 0, 0, 6)
    st["exh_chase"] = min(st["exhaustion"], _int(raw.get("exh_chase"), 0, 0, 6))
    c = raw.get("conc")
    if isinstance(c, dict) and str(c.get("spell") or "").strip():
        st["conc"] = {"spell": str(c["spell"]).strip()[:100], "rounds": _int(c.get("rounds"), None, 1, 99999),
                      "of": _int(c.get("of"), None, 1, 99999)}      # of — сколько раундов было в начале (нить в трекере)
        if _int(c.get("lvl"), 0, 0, 9):          # каким кругом наложено: от него растёт урон зоны на поле (turntables/vtt_zones.py)
            st["conc"]["lvl"] = _int(c.get("lvl"), 0, 0, 9)
        if c.get("one"):          # прибавка «одному броску» этого заклинания уже ушла (turntables/spell_adds.py)
            st["conc"]["one"] = 1
        if c.get("id"):           # метка этой концентрации: по ней её узнают состояния, которые она держит (turntables/conc_holds.py)
            st["conc"]["id"] = str(c["id"])[:16]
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
    by = _dice_map(raw.get("hd_used_by"))            # мультикласс: сколько потрачено костей каждого вида (turntables/multiclass.py)
    if by and st["hd_used"]:
        st["hd_used_by"] = by
    back = raw.get("hd_back") if isinstance(raw.get("hd_back"), dict) else {}
    if _int(back.get("n"), 0, 0, 20) and _dice_map(back.get("was")):
        st["hd_back"] = {"n": _int(back["n"], 1, 1, 20), "was": _dice_map(back["was"])}      # игрок выбирает, какие вернулись после отдыха
    res = []
    for r in (raw.get("resources") or [])[:30]:
        if isinstance(r, dict) and str(r.get("name") or "").strip():
            mx = _int(r.get("max"), 1, 0, 999)
            res.append({"key": r.get("key") if isinstance(r.get("key"), str) else None,
                        "name": str(r["name"]).strip()[:75], "max": mx,
                        "cur": _int(r.get("cur"), mx, 0, 999),
                        "reset": r.get("reset") if r.get("reset") in ("short", "long", "none", "zero") else "long"})
    st["resources"] = res
    c = raw.get("coins") if isinstance(raw.get("coins"), dict) else {}
    st["coins"] = {k: _int(c.get(k), 0, 0, 10**7) for k in ("pp", "gp", "ep", "sp", "cp")}
    lod = raw.get("lodging")
    if isinstance(lod, dict) and _int(lod.get("night")) is not None:
        st["lodging"] = {"night": _int(lod["night"], 0, 0, 10**9), "n": _int(lod.get("n"), 1, 1, 10**6), "level": str(lod.get("level") or "")[:20]}
    fd = food_rules.clean_state(raw.get("food"))                 # голод: дни без еды и съеденное сегодня (turntables/food.py)
    if fd:
        st["food"] = fd
    st["works"] = downtime_rules.clean_works(raw.get("works"))
    st["prep_open"] = "gm" if raw.get("prep_open") == "gm" else raw.get("prep_open") is not False
    if st["prep_open"] and isinstance(raw.get("prep_left"), list):       # мультикласс: какие классы ещё не меняли список после отдыха
        st["prep_left"] = [str(x)[:40] for x in raw["prep_left"]][:13]
    st["marks"] = M.clean(raw.get("marks"))
    M.tidy(st)
    contagion.tidy(st)
    tg = raw.get("toggles") if isinstance(raw.get("toggles"), dict) else {}
    st["toggles"] = {k: True for k in ("gwm", "ss", "reckless", "rage") if tg.get(k)}
    w = raw.get("waits") if isinstance(raw.get("waits"), dict) else {}
    st["waits"] = {k: _int(w[k], 0, 0, d) for k, d in WAIT_DICE.items() if k in w}
    dl = raw.get("daily") if isinstance(raw.get("daily"), dict) else {}
    dl = {k: [[_int(x[0], 1, 1, DAILY[k][0]), x[1][:24] if isinstance(x[1], str) and x[1] else 1 if x[1] else 0] for x in dl[k][:9] if isinstance(x, (list, tuple)) and len(x) == 2]
          for k in DAILY if isinstance(dl.get(k), list)}
    st["daily"] = {k: v for k, v in dl.items() if v}
    f = raw.get("form") if isinstance(raw.get("form"), dict) and raw["form"].get("name") else None
    if f:
        f = dict(f, hp=_int(f.get("hp"), 1, 0, 9999), hp_max=_int(f.get("hp_max"), 1, 1, 9999), ac=_int(f.get("ac"), 10, 0, 40),
                 **({"pts": _int(f.get("pts"), 0, 0, 99)} if f.get("pts") else {}))
    st["form"] = f
    untie(st)
    ac_effects.sweep(st)
    st["shock"] = [{"id": _int(x.get("id"), 0, 0, 10**15), "n": _int(x.get("n"), 1, 1, 9999), "max": _int(x.get("max"), 1, 1, 9999),
                    "stage": "table" if x.get("stage") == "table" else "save"}
                   for x in (raw.get("shock") if isinstance(raw.get("shock"), list) else [])[:9] if isinstance(x, dict)]
    st["inj"] = [dict({"id": _int(x.get("id"), 0, 0, 10**15), "stage": x["stage"]},
                      **{k: str(x[k])[:n] for k, n in (("why", 12), ("text", 160), ("mid", 12)) if x.get(k)},
                      **({"n": _int(x["n"], 1, 1, 20)} if x.get("n") else {}))
                 for x in (raw.get("inj") if isinstance(raw.get("inj"), list) else [])[:9]
                 if isinstance(x, dict) and x.get("stage") in ("ask", "roll", "loss", "got", "dash", "med")]
    st["inj_cb"] = _int(raw.get("inj_cb"), 0, 0, 10**12)
    bs = raw.get("bonus_slots") if isinstance(raw.get("bonus_slots"), dict) else {}
    bs = {str(k): _int(v, 0, 0, 9) for k, v in bs.items() if str(k) in "12345" and _int(v, 0, 0, 9)}
    if bs:
        st["bonus_slots"] = bs           # ячейки «Источника магии» сверх обычных — до долгого отдыха
    for k in ("surge_next", "rest_exh"):
        if raw.get(k):
            st[k] = True
    if raw.get("form_end"):
        st["form_end"] = _int(raw.get("form_end"), 0, 0, 10**12)
    if raw.get("overchannel"):           # «Перегрузка» волшебника воплощения: сколько раз с вредом до долгого отдыха
        st["overchannel"] = _int(raw.get("overchannel"), 0, 0, 99)
    for k in ("died", "luck_log", "dust", "repose"):      # dust — «Распад» обратил в прах; repose — «Нетленные останки»
        if raw.get(k):
            st[k] = raw[k]
    return st


def untie(st):
    """Облики, которые включаются вместе с яростью или «Диким обликом» (метка end = rage, wild), кончаются с ними же:
    вместе с сопротивлением, состоянием и прибавкой к КД. Ярость кончается десятком путей, поэтому смотрим на итог."""
    on = {"rage": st["toggles"].get("rage"), "wild": (st["form"] or {}).get("kind") == "wild", "temp": st["temp"] > 0}
    gone = [m for m in st["marks"] if m.get("end") in on and not on[m["end"]]]
    for m in gone:
        M.remove(st, m["id"])
        st["exhaustion"] = min(6, st["exhaustion"] + (m.get("tire") or 0))          # «Неудержимый»: после ярости — истощение
    names = {(m["t"], m.get("src")) for m in gone}
    if names:
        st["ac_effects"] = [e for e in st["ac_effects"] if not (e["key"] == "custom" and (e.get("label"), e.get("source")) in names)]


def _dice_map(raw):
    """{"10": 2, "6": 1} — кости хитов по видам из сохранённого состояния."""
    return {k: _int(raw.get(k), 0, 0, 20) for k in ("6", "8", "10", "12") if _int(raw.get(k), 0, 0, 20)} if isinstance(raw, dict) else {}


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
    gate = None                           # порог «Фаз босса»: fn(было, стало, notes) → сколько хитов останется (turntables/boss_phases.py)
    keep_conc = False                     # урон не сбивает концентрацию: напарник-заклинатель 20 уровня (turntables/sidekicks.py)

    def __init__(self, name, hp_max=None, is_pc=True, level=1, con_save=None, war_caster=False,
                 presets=None, slots=None, pact=None, calc=None, dead=False, hook=None, nums=None, guard=None, key=""):
        self.calc = calc or {}
        self.guard = guard                # fn(состояние, st) — аура рядом, под которой оно не ложится (turntables/auras.py)
        self.key = key                    # «pc:1» — чтобы умение, которое включается само, знало хозяина
        self.dice = MC.calc_dice(self.calc)          # кости хитов по видам: у мультикласса их несколько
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
        self.hook = hook                  # fn(событие, st, ctx, сведения, notes) — правила о ранах кампании (turntables/wounds.py)

        self.nums = nums or RN.BOOK       # числа правил кампании: Сл концентрации, спасбросок от смерти (turntables/rule_nums.py)

    def tell(self, event, st, info, notes):
        if self.hook:
            self.hook(event, st, self, info, notes)


# заклинания, меняющие максимум хитов: метка заклинания с add (turntables/spell_effects.py)
MAXHP_SPELLS = ("aid", "heroes-feast", "harm")


def spell_mark(st, sp):
    return next((m for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") == sp), None)


def drop_spell_mark(st, sp):
    m = spell_mark(st, sp)
    if m:
        st["marks"] = [x for x in st["marks"] if x is not m]
        M.drop_linked(st, [m])
    return m


EXH_HALF, EXH_DEAD = 4, 6          # истощение: с 4-й степени максимум хитов вдвое меньше, 6-я — смерть (Книга игрока, приложение А)


def max_hp(st, ctx):
    """Максимум хитов с «Подмогой», «Пиром героев» и «Поражением» (не меньше 1); с 4-й степени истощения — вдвое меньше."""
    if not ctx.hp_max:
        return ctx.hp_max
    add = sum(m.get("add") or 0 for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") in MAXHP_SPELLS)
    add += sum(m.get("add") or 0 for m in st.get("marks") or [] if m.get("sp") == "inj-fester")     # гноящаяся рана (таблицы)
    add += sum(m.get("mhp") or 0 for m in st.get("marks") or [])                                    # болезнь (turntables/diseases.py)
    top = max(1, ctx.hp_max + add)
    return max(1, top // 2) if (st.get("exhaustion") or 0) >= EXH_HALF else top


def exhausted(st, ctx, notes):
    """Что истощение делает с хитами и жизнью. С 4-й степени максимум хитов вдвое меньше: лишние хиты пропадают и не возвращаются,
    когда истощение спадёт. 6-я степень — смерть; «Защита от смерти» и порог босса её отменяют, тогда степень остаётся пятой.
    Истощение меняют многие окна, поэтому зовётся после любой его смены и при записи состояния; повторный вызов ничего не меняет."""
    lv = st.get("exhaustion") or 0
    if lv >= EXH_HALF and ctx.hp_max:
        st["hp"] = current_hp(st, ctx)
    gone = current_hp(st, ctx) == 0 and (not ctx.is_pc or st["death"]["f"] >= 3)
    if lv >= EXH_DEAD and not ctx.dead and not gone and not kill(st, ctx, f"истощение {lv} — смерть.", notes):
        st["exhaustion"] = EXH_DEAD - 1
        notes.append(f"{ctx.name}: истощение остаётся {st['exhaustion']}.")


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
    ctx.tell("fester", st, {"mid": m["id"]}, notes)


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
    if ctx.gate and current_hp(st, ctx):
        left = ctx.gate(current_hp(st, ctx), 0, notes)
        if left > 0:                      # босс на пороге: мгновенная смерть меняет ему фазу
            st["hp"] = left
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
    st["shock"] = []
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


def break_veil(st, ctx, attack, cast, harm, notes):
    """Невидимость, которая кончается раньше срока. brk: harm — атаковал, нанёс урон или заставил пройти спасбросок
    («Исчезновение»), cast — атаковал или наложил заклинание («Плащ теней», «Туманное исчезновение»)."""
    for c in [x for x in st["conditions"] if x.get("brk") and (attack or (cast if x["brk"] == "cast" else harm))]:
        _remove_condition(st, c["key"])
        st["marks"] = [m for m in st.get("marks") or [] if not (c.get("by") and m.get("t") == c["by"] and m.get("sp"))]
        why = "атака" if attack else "заклинание" if c["brk"] == "cast" else "урон или спасбросок"
        notes.append(f"{ctx.name}: закончилось «{c.get('by') or D.CONDITIONS_BY_ID[c['key']]['name']}», невидимости больше нет: {why}.")


def _add_condition(st, key, rounds=None, until=None, save=None):
    st["conditions"] = [c for c in st["conditions"] if c["key"] != key] if until or rounds or save else st["conditions"]
    if not any(c["key"] == key for c in st["conditions"]):
        item = {"key": key, "rounds": rounds}
        if until:
            item["until"] = until
        if save:
            item["save"] = save
        st["conditions"].append(item)


SAVE_WHEN = {"start": " в начале хода", "end": " в конце хода", "hurt": ", когда получит урон"}       # повторный спасбросок состояния


def save_label(sv):
    return f"спасбросок {SAVE_ABILITIES[sv['ab']]} Сл {sv['dc']}{SAVE_WHEN[sv['when']]}"


def immune_by_spell(st, key):
    """Иммунитет к состоянию от заклинания («Героизм» — к испугу, «Пир героев» — к испугу и отравлению): название или ''."""
    m = next((x for x in st.get("marks") or [] if x["k"] == "spell" and key in (x.get("ci") or "").split(",")
              or any(t.startswith("imm:") and key in t[4:].split(",") for t in (x.get("rf") or "").split())), None)      # облик умения
    return (m.get("t") or "").split(":")[0] if m else ""


def add_condition(st, ctx, key, rounds, until, notes, save=None, brk=None, conc=None):
    """Наложить состояние (из окна «Действие»). Недееспособность обрывает концентрацию.
    save = {"ab", "dc", "when"} — повторный спасбросок в начале/конце каждого хода цели или когда её ранят, успех снимает состояние;
    brk = (вид, название) — когда оно кончится раньше срока (break_veil);
    conc = {"src", "spell", "id"} — чья концентрация его держит: кончится она — снимется и оно (turntables/conc_holds.py)."""
    if key not in D.CONDITIONS_BY_ID:
        return
    imm = immune_by_spell(st, key)
    if imm:
        notes.append(f"{ctx.name}: иммунитет к состоянию «{D.CONDITIONS_BY_ID[key]['name'].lower()}» («{imm}»).")
        return
    aura = ctx.guard(key, st) if ctx.guard else None
    if aura and aura["sure"]:
        notes.append(f"{ctx.name}: состояние «{D.CONDITIONS_BY_ID[key]['name'].lower()}» не действует — {aura['name']}.")
        return
    had = any(c["key"] == key for c in st["conditions"])
    _add_condition(st, key, rounds, until, save)
    if brk and brk[0]:
        next(c for c in st["conditions"] if c["key"] == key).update(brk=brk[0], by=brk[1])
    if conc and (not had or until or rounds or save):          # то же состояние от другого источника уже лежало и осталось как было — оно не наше
        next(c for c in st["conditions"] if c["key"] == key)["conc"] = dict(conc)
    tail = f" ({rounds} р.)" if rounds else (f" ({until['label']})" if until and until.get("label") else "")
    if save:
        tail += f"; {save_label(save)}"
    notes.append(f"{ctx.name}: {D.CONDITIONS_BY_ID[key]['name'].lower()}{tail}.")
    if aura:
        notes.append(f"{ctx.name}: {aura['near']} — состояние не действует, снимите его: {aura['name']}.")
    if D.CONDITIONS_BY_ID[key]["incap"]:
        _end_conc(st, ctx, f"состояние «{D.CONDITIONS_BY_ID[key]['name'].lower()}»", notes)


def beyond(notes, name, keys):
    """Строки add_condition без самого «Торин: отравлен (600 р.)»: своя строка лога уже сказала это понятнее."""
    said = tuple(f"{name}: {D.CONDITIONS_BY_ID[k]['name'].lower()}" for k in keys if k in D.CONDITIONS_BY_ID)
    return [n for n in notes if not n.startswith(said)]


def turn_event(st, ctx, who, when, notes):
    """Начало или конец чьего-то хода: снимаем эффекты «до начала/конца следующего хода»."""
    ac_effects.tick(st, who, when)
    for m in M.turn_event(st, who, when):
        notes.append(f"{ctx.name}: заклинание «{m.get('spell')}» сработало, но что вышло — не записано." if m["k"] == "fired" else
                     f"{ctx.name}: закончилось «{m.get('t') or M.KINDS[m['k']]}».")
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
            out["hints"].append(f"Истощение {st['exhaustion']}: {eff}."
                                + (f" От погони: {st['exh_chase']}, пройдёт за короткий отдых." if st.get("exh_chase") else ""))
        if ctx.is_pc and st["inspiration"] and not down:
            out["private"].append("Есть вдохновение: можно потратить на преимущество в одном броске.")
        for m in st.get("marks") or []:          # заклинания на существе: «Маяк надежды», «Аура живучести»…
            if m["k"] == "spell" and m.get("note"):
                out["hints"].append(f"«{(m.get('t') or '').split(':')[0]}»: {m['note']}")
            elif m["k"] == "marked":
                out["hints"].append(f"{m.get('t')}. Уход из досягаемости без «Отхода» — удар вслед с преимуществом, даже если реакция потрачена.")
            elif M.from_table(m) and m.get("note"):          # травмы и безумие из таблиц: «перед действием — спасбросок ТЕЛ»
                out["private" if str(m.get("src")).startswith("aff:") else "hints"].append(m["note"])          # недуг — только хозяину и Мастеру
    for c in st["conditions"]:
        sv = c.get("save")
        if sv and sv["when"] == when:
            out["saves"].append((c["key"], sv))
            sick = contagion.trying(st, c["key"])
            out["hints"].append(f"В {'начале' if when == 'start' else 'конце'} хода: спасбросок {SAVE_ABILITIES[sv['ab']]} Сл {sv['dc']} против "
                                + (f"«Заражения»: {contagion.score(sick)}." if sick else f"«{D.CONDITIONS_BY_ID[c['key']]['name']}», успех снимает состояние."))
    for m in st.get("marks") or []:          # проклятие без состояния: «Глиф кровопотери» — sv = «con:15:end»
        ab, _, rest = str(m.get("sv") or "").partition(":")
        dc, _, at = rest.partition(":")
        if ab in SAVE_ABILITIES and dc.isdigit() and at == when:
            out["saves"].append(("mark:" + m["id"], {"ab": ab, "dc": int(dc), "when": when, "name": m["t"].split(":")[0]}))
            out["hints"].append(f"В {'начале' if when == 'start' else 'конце'} хода: спасбросок {SAVE_ABILITIES[ab]} Сл {dc} против «{m['t'].split(':')[0]}», успех снимает.")
    return out


def _remove_condition(st, key):
    st["conditions"] = [c for c in st["conditions"] if c["key"] != key]


def counter_index(st, ctx, key):
    """Номер счётчика класса в трекере по ключу. Счётчика ещё нет — заводится полным, как по кнопке «+ Ресурсы класса»:
    окно «Действие» тратит его при первом же применении умения. Такого счётчика у существа нет → −1."""
    i = next((n for n, r in enumerate(st["resources"]) if r.get("key") == key), None)
    if i is not None:
        return i
    p = next((x for x in ctx.presets if x[0] == key), None)
    if p is None:
        return -1
    st["resources"].append({"key": p[0], "name": p[1], "max": p[2], "cur": D.filled(p), "reset": p[3] if len(p) > 3 else "long"})
    return len(st["resources"]) - 1


def sync_resources(st, ctx):
    """Максимум ресурсов класса пересчитывается по уровню; свои ресурсы — как задал игрок."""
    pm = {p[0]: p for p in ctx.presets}
    for r in st["resources"]:
        if r["key"] in pm:
            r["max"] = pm[r["key"]][2]
            r["name"] = pm[r["key"]][1]
            r["reset"] = pm[r["key"]][3]
        r["cur"] = max(0, min(r["cur"], r["max"]))


def wait_rest(st):
    """Долгий отдых позади: умения «раз в 1к4 долгих отдыха». Бросок ещё не вписан — остаётся 0, его спросит окно отдыха (rest_day.py)."""
    waits = st["waits"]
    for r in st["resources"]:
        k = r.get("key")
        if k not in WAIT_DICE:
            continue
        if r["cur"] >= r["max"]:
            waits.pop(k, None)
        elif waits.get(k):
            wait_set(st, r, waits[k] - 1)
        else:
            waits[k] = 0


def wait_set(st, r, left):
    """Осталось left долгих отдыхов; ни одного — умение вернулось."""
    if left > 0:
        st["waits"][r["key"]] = left
    else:
        r["cur"] = r["max"]
        st["waits"].pop(r["key"], None)


def wait_label(st, key):
    """Когда вернётся: подпись счётчика вместо «вручную»."""
    n = st["waits"].get(key)
    return f"ещё {n} {'долгий отдых' if n == 1 else 'долгих отдыха'}" if n else "раз в 1к4 долгих отдыха"


def daily_set(st, key, values):
    """Броски на день вписаны: счётчик полон, все ещё не потрачены."""
    st["daily"][key] = [[v, 0] for v in values]


def daily_spent(st, key, v):
    """Потрачено умением («Экспериментальный эликсир» в окне действия): гаснет первый целый с таким числом."""
    one = next((x for x in st["daily"].get(key) or [] if x[0] == v and not x[1]), None)
    if one:
        one[1] = 1


def daily_view(st, key):
    """Жетоны счётчика вместо монет: [{"v": выпало, "n": название, "used", "i"}]; броски не вписаны — пусто."""
    return [{"v": v, "n": DAILY[key][2](v), "used": bool(used), "i": i} for i, (v, used) in enumerate(st["daily"].get(key) or [])] if key in DAILY else []


def table_damage(st, ctx, notes):
    """Урон и безумие из таблиц: «урон приводит в чувство» снимает оцепенение, «от урона — спасбросок МДР Сл 15»."""
    wake = [m for m in st.get("marks") or [] if m.get("sp") == "mad-wake"]
    if wake:
        whole = {m.get("src") for m in wake if str(m.get("src")).startswith("aff:")}          # у недуга вместе с состоянием уходит и сама метка
        wake = [m for m in st["marks"] if m in wake or m.get("src") in whole]
        st["marks"] = [m for m in st["marks"] if m not in wake]
        M.drop_linked(st, wake)
        notes.append(f"{ctx.name}: урон приводит в чувство — безумие отступило.")
    wake = [m for m in st.get("marks") or [] if m.get("sp") == "psn-wake"]          # яд: «без сознания, пока не ранят»
    if wake:
        st["marks"] = [m for m in st["marks"] if m.get("sp") != "psn-wake"]
        M.drop_linked(st, wake)
        notes.append(f"{ctx.name}: урон приводит в чувство.")
    contagion.hurt(sys.modules[__name__], st, ctx, notes)
    if any(m.get("sp") == "mad-confuse" for m in st.get("marks") or []):
        notes.append(f"{ctx.name}: не в себе, нужен спасбросок Мудрости Сл 15; провал — минуту ведёт себя как под «Смятением».")


def ward_of(st, calc):
    """Созданная «Магическая защита»: (описание, счётчик хитов) или (None, None).
    Создана — когда счётчик «Создать…» уже потрачен (он восстанавливается на долгом отдыхе)."""
    for p in ((calc or {}).get("fx") or {}).get("pool") or []:
        if p.get("kind") != "ward":
            continue
        made = next((r for r in st["resources"] if r.get("key") == p.get("made")), None)
        ward = next((r for r in st["resources"] if r.get("key") == p.get("res")), None)
        if made is not None and made["cur"] == 0 and ward is not None:
            return p, ward
    return None, None


def ward_take(st, calc, n, who, notes):
    """Урон n сначала принимает «Магическая защита»: → сколько осталось существу."""
    p, ward = ward_of(st, calc)
    if not p or ward["cur"] <= 0 or n <= 0:
        return n
    take = min(ward["cur"], n)
    ward["cur"] -= take
    notes.append(f"{who}: {p['name']} принимает {take} урона (осталось {ward['cur']}/{ward['max']})"
                 + (f", {n - take} переходит дальше." if n > take else "."))
    return n - take


# Умения рас при падении до 0 узнаются по своему счётчику (в fx.trigger — только класс и черты)
RACE_ZERO = [
    {"on": "zero", "do": "one", "res": "relentless", "name": "Непоколебимая стойкость"},                # полуорк
    {"on": "zero", "do": "ask", "res": "parasite_tenacity", "name": "Стойкость паразита",               # споровый флорен
     "ask": "если урон не кислотой и не крит — спасбросок Телосложения Сл {dc_half}: успех — 1 хит вместо 0 "
            "(впишите лечение 1 и отметьте счётчик)"},
]


def _zero_trig(ctx):
    race = [t for t in RACE_ZERO if any(p[0] == t["res"] for p in ctx.presets or [])]
    return race + [t for t in ((ctx.calc or {}).get("fx") or {}).get("trigger") or [] if t.get("on") == "zero"]


def zero_guard(st, ctx, n, notes):
    """Хиты героя падают до 0, мгновенной смерти нет: «Бессмертный страж» и «Непоколебимая стойкость»
    полуорка — остаётся 1 хит (True, счётчик тратится); «Сила могилы», «Стойкость паразита», «Огненное возрождение»,
    «Стойкость перед смертью» — напоминание с Сл и числами, пока
    счётчик не потрачен."""
    if not ctx.is_pc:
        return False
    for t in _zero_trig(ctx):
        r = None
        if t.get("need") == "rage" and not (st.get("toggles") or {}).get("rage"):
            continue
        if t.get("res"):
            r = next((x for x in st["resources"] if x.get("key") == t["res"]), None)
            if r is None:
                p = next((x for x in ctx.presets if x[0] == t["res"]), None)
                if p is None:
                    continue
                r = {"key": p[0], "name": p[1], "max": p[2], "cur": p[2], "reset": p[3] if len(p) > 3 else "long"}
                st["resources"].append(r)
            if r["cur"] <= 0:
                continue
        if t.get("do") == "one":
            r["cur"] -= t.get("n", 1)
            half = max(1, (max_hp(st, ctx) or 2) // 2)
            hp, temp = (half if t.get(k) == "half" else int(t.get(k) or 0) for k in ("hp", "temp"))
            hp = max(1, hp)
            st["_hp0"] = hp                  # сколько хитов вместо 0 — заберёт _damage
            st["temp"] = max(st["temp"], temp)
            notes.append(f"{ctx.name}: «{t['name']}» — вместо 0 остаётся {hp} {'хит' if hp == 1 else 'хитов'}"
                         + (f" и {temp} временных" if temp else "") + f" (осталось {r['cur']}/{r['max']}).")
            if t.get("stance"):              # вместе с этим начинается облик: «Вуаль смерти»
                ctx.tell("zero_stance", st, {"key": t["stance"]}, notes)
            if t.get("flip"):                # «Вторая половина»: ярость сменяется на обратное
                ctx.tell("zero_flip", st, {"name": t["name"]}, notes)
            ctx.tell("guard", st, {"res": t.get("res"), "name": t["name"]}, notes)          # «Орочье буйство»: удар в ответ
            return True
        if t.get("do") == "ask":
            notes.append(f"{ctx.name}: «{t['name']}» — " + t["ask"].format(dc=5 + n, dc_half=5 + n // 2, half=max(1, (max_hp(st, ctx) or 2) // 2)) + ".")
    return False


def rage_awake(st, ctx):
    """«Ярость превыше смерти»: в ярости на 0 хитах герой не теряет сознание. «Вечная гордыня» — и без ярости, пока есть чем платить (keep)."""
    raging = bool((st.get("toggles") or {}).get("rage"))
    return next((t for t in _zero_trig(ctx) if t.get("do") == "awake" and (not t.get("keep") and raging or t.get("keep") and res_left(st, ctx, t["keep"][0]) >= t["keep"][1])), None)


def res_left(st, ctx, key):
    r = next((x for x in st["resources"] if x.get("key") == key), None)
    return r["cur"] if r else next((x[2] for x in ctx.presets if x[0] == key), 0)


def keep_awake(st, ctx, spend, notes):
    """Начало хода при 0 хитов: «Вечная гордыня» — платите 1 ци или теряете сознание. → изменилось ли состояние."""
    if current_hp(st, ctx) != 0 or ctx.dead or any(c["key"] == "unconscious" for c in st["conditions"]):
        return False
    t = next((t for t in _zero_trig(ctx) if t.get("do") == "awake" and t.get("keep")), None)
    if not t or (st.get("toggles") or {}).get("rage") and any(x.get("do") == "awake" and not x.get("keep") for x in _zero_trig(ctx)):
        return False
    spent, err = spend(st, ctx, t["keep"][0], t["keep"][1])
    if err:
        _add_condition(st, "unconscious")
        notes.append(f"{ctx.name}: «{t['name']}» — платить нечем, без сознания.")
    else:
        notes.append(f"{ctx.name}: «{t['name']}» — в сознании при 0 хитов ({spent}).")
    return True


def damage(st, ctx, n, notes, crit=None):
    """Урон существу; потом — правила о ранах кампании (массивный урон): сколько дошло, от какого максимума, что осталось.
    crit — урон от критического попадания: True или False, когда это известно (окно «Действие»), None — когда урон вписан в хиты."""
    form = st.get("form")
    top = _int(form.get("hp_max"), 1) if form else max_hp(st, ctx)
    was = _int(form.get("hp"), 0) if form else current_hp(st, ctx)
    took = _damage(st, ctx, n, notes, crit)
    now = current_hp(st, ctx)
    if now == 0 or st["death"]["f"] >= 3:
        st["shock"] = []                 # без сознания спасбросок потрясения не нужен
    if took:
        ctx.tell("hurt", st, {"n": took, "max": top, "was": was, "now": now}, notes)


def _damage(st, ctx, n, notes, crit=None):
    """→ сколько урона дошло до существа (вместе с тем, что приняли временные хиты)."""
    if n <= 0:
        return 0
    n = ward_take(st, ctx.calc, n, ctx.name, notes)      # «Магическая защита» волшебника ограждения — раньше временных хитов
    if n <= 0:
        return 0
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
            if ctx.hp_max and rest >= max_hp(st, ctx):      # Книга игрока, с. 197: такой урон при 0 хитов убивает сразу
                _remove_condition(st, "unconscious")
                st["death"] = {"s": 0, "f": 3}
                notes.append(f"{ctx.name}: урон при 0 хитов ({rest}) не меньше максимума хитов — мгновенная смерть,"
                             " персонаж погибает. Если это ошибка, нажмите «Отменить».")
                _end_conc(st, ctx, "персонаж погиб", notes)
                return n
            st["death"]["f"] = min(3, st["death"]["f"] + (2 if crit else 1))       # там же: крит — два провала
            notes.append(f"{ctx.name}: " + ("критический удар при 0 хитов даёт два провала" if crit else "урон при 0 хитов даёт провал")
                         + f" спасброска от смерти ({st['death']['f']}/3)."
                         + (" Если это был критический удар, отметьте ещё один провал." if crit is None else ""))
            if st["death"]["f"] >= 3:
                notes.append(f"{ctx.name}: три провала, персонаж погибает.")
        else:
            new = cur - rest
            if ctx.gate:
                new = ctx.gate(cur, new, notes)
            if new <= 0 and cur > 0 and death_ward(st, ctx, notes):
                new = 1
            elif new <= 0 and cur > 0 and not (ctx.hp_max and -new >= max_hp(st, ctx)) and zero_guard(st, ctx, rest, notes):
                new = st.pop("_hp0", 1)  # «Бессмертный страж», «Непоколебимая стойкость»
            if new <= 0:
                st["hp"] = 0
                if ctx.hp_max and -new >= max_hp(st, ctx):
                    if ctx.is_pc:       # мгновенная смерть: три провала — сайт отметит героя погибшим (app.save_char_state)
                        _remove_condition(st, "unconscious")
                        st["death"] = {"s": 0, "f": 3}
                        notes.append(f"{ctx.name}: оставшийся урон ({-new}) не меньше максимума хитов — мгновенная смерть,"
                                     " персонаж погибает. Если это ошибка, нажмите «Отменить».")
                        _end_conc(st, ctx, "персонаж погиб", notes)
                        return n
                    notes.append(f"{ctx.name}: оставшийся урон ({-new}) не меньше максимума хитов. По правилам это мгновенная смерть.")
                up = rage_awake(st, ctx) if ctx.is_pc else None
                if up and up.get("keep"):
                    st["death"] = {"s": 0, "f": 0}
                    notes.append(f"{ctx.name}: хиты упали до 0, но «{up['name']}» — в сознании. Спасброски от смерти идут; в начале каждого хода — плата.")
                elif up:
                    st["death"] = {"s": 0, "f": 0}
                    notes.append(f"{ctx.name}: хиты упали до 0, но «Ярость превыше смерти» — в сознании, пока длится ярость. "
                                 "Спасброски от смерти идут; три провала убьют только с концом ярости, если хиты всё ещё 0.")
                elif ctx.is_pc:
                    _add_condition(st, "unconscious")
                    st["death"] = {"s": 0, "f": 0}
                    notes.append(f"{ctx.name}: хиты упали до 0. Без сознания, начинаются спасброски от смерти.")
                else:
                    notes.append(f"{ctx.name}: хиты упали до 0.")
                _end_conc(st, ctx, "хиты упали до 0", notes)
                return n
            st["hp"] = new
    if st["conc"] and not ctx.keep_conc and not steady(ctx, st["conc"].get("spell")):
        dc = max(ctx.nums["conc_dc"], n // 2)
        st["conc_check"] = max(dc, st["conc_check"] or 0)
        st["conc_check_id"] = int(time.time() * 1000)
        notes.append(f"{ctx.name}: получен урон {n}. Спасбросок Телосложения Сл {st['conc_check']}, "
                     f"чтобы сохранить концентрацию на «{st['conc']['spell']}».")
    return n


def steady(ctx, spell):
    """Урон не сбивает концентрацию на этом заклинании: оно названо в умении или его школа («Фокусированный вызов»)."""
    on = (ctx.calc.get("fx") or {}).get("steady") or ()
    return spell in on or any(x.startswith("school:") for x in on) and any(
        "school:" + s["school"] in on for s in D.SPELLS_BY_ID.values() if s["name"].lower() == str(spell or "").lower())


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
    worn = st["exhaustion"] >= EXH_DEAD       # с шестой степенью вернувшийся тут же умер бы снова
    if worn:
        st["exhaustion"] = EXH_DEAD - 1
    if down or full:
        _remove_condition(st, "unconscious")
        st["death"] = {"s": 0, "f": 0}
        st["hp"] = None if full or max_hp(st, ctx) == 1 else 1
    st.pop("dust", None)
    st.pop("repose", None)
    notes.append(f"{ctx.name} возвращается к жизни{' с полными хитами' if full else ' с 1 хитом' if down else ''}.")
    if worn:
        notes.append(f"{ctx.name}: истощение снижено до {st['exhaustion']} — с шестой степенью смерть наступила бы снова.")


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
                if (old or {}).get("conc"):          # срок поправили руками — держит его всё та же концентрация
                    st["conditions"][-1]["conc"] = old["conc"]
    after = {c["key"] for c in st["conditions"]}
    for key in after - before:
        notes.append(f"{ctx.name}: {D.CONDITIONS_BY_ID[key]['name'].lower()}.")
    for key in before - after:
        notes.append(f"{ctx.name}: больше не {D.CONDITIONS_BY_ID[key]['name'].lower()}.")
    if exhaustion is not None and exhaustion != st["exhaustion"]:
        if exhaustion < EXH_HALF <= st["exhaustion"] and ctx.hp_max:          # половинный максимум уходит, а хиты остаются какими были
            st["hp"] = current_hp(st, ctx)
        st["exhaustion"], said = exhaustion, len(notes)
        exhausted(st, ctx, notes)
        if len(notes) == said:              # о гибели на шестой степени уже сказано
            notes.append(f"{ctx.name}: истощение {exhaustion} ({D.EXHAUSTION[exhaustion].lower()})"
                         + (f", хитов {hp_str(st, ctx)}" if EXH_HALF <= exhaustion < EXH_DEAD and ctx.hp_max else "") + ".")
    if has_incap(st):
        incap = next(D.CONDITIONS_BY_ID[c["key"]]["name"].lower() for c in st["conditions"]
                     if D.CONDITIONS_BY_ID[c["key"]]["incap"])
        _end_conc(st, ctx, f"состояние «{incap}»", notes)


def start_concentration(st, ctx, spell, rounds, notes):
    spell = (spell or "").strip()[:100]
    if not spell:
        return
    if has_incap(st):
        notes.append(f"{ctx.name}: нельзя концентрироваться, пока недееспособен.")
        return
    if st["conc"]:
        notes.append(f"{ctx.name}: концентрация на «{st['conc']['spell']}» прервана, начата новая.")
    st["conc"] = {"spell": spell, "rounds": rounds, "of": rounds, "id": os.urandom(4).hex()}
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
        if m.get("eye") == "none":          # скрытая спутница видимой метки (недуги): о ней не говорим
            continue
        notes.append(f"{ctx.name}: закончилось «{(m.get('t') or M.KINDS[m['k']]).split(':')[0]}».")
        if m["k"] == "rage":
            st["toggles"].pop("rage", None)
        if m.get("tl"):
            st["temp"] = 0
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


def pass_time(st, ctx, minutes, notes, rest=False):
    """Вне боя прошло minutes минут (часы мира или отдых): сроки в раундах короче на столько же (минута — 10 раундов),
    истёкшее снимается. Эффекты «до начала (конца) хода» живут не дольше раунда — кончаются от любой минуты.
    rest — отдых: эффекты КД и метки он считает сам (short_rest, long_rest, marks.end_rest). → [что закончилось]."""
    if not minutes or minutes <= 0:
        return []
    rounds, gone = minutes * 10, []
    if not rest:
        keep = []
        for e in st.get("ac_effects") or []:
            if e.get("until") or (e.get("rounds") and e["rounds"] <= rounds):
                gone.append(e.get("label") or ac_effects.SPECS[e["key"]][0])
                continue
            if e.get("rounds"):
                e["rounds"] -= rounds
            keep.append(e)
        st["ac_effects"] = keep
        for m in M.pass_time(st, minutes):
            if m.get("eye") == "none":
                continue
            gone.append((m.get("t") or M.KINDS[m["k"]]).split(":")[0])
            if m["k"] == "rage":
                st["toggles"].pop("rage", None)
            if m.get("tl"):
                st["temp"] = 0
            if m.get("cs"):
                restore_suppressed(st, ctx, m, notes, elapsed=10 ** 6)
            if m.get("sp") == "sleep" and any(c["key"] == "unconscious" for c in st["conditions"]) and current_hp(st, ctx) != 0:
                _remove_condition(st, "unconscious")
    keep = []
    for c in st["conditions"]:
        if c.get("until") or (c["rounds"] is not None and c["rounds"] <= rounds):
            gone.append(D.CONDITIONS_BY_ID[c["key"]]["name"])
            continue
        if c["rounds"] is not None:
            c["rounds"] -= rounds
        keep.append(c)
    st["conditions"] = keep
    if gone:
        notes.append(f"{ctx.name}: " + ("закончилось " if len(gone) == 1 else "закончились ") + ", ".join(f"«{x}»" for x in gone) + ".")
    if st["conc"] and st["conc"]["rounds"] is not None:
        st["conc"]["rounds"] -= rounds
        if st["conc"]["rounds"] <= 0:
            notes.append(f"{ctx.name}: закончилась длительность «{st['conc']['spell']}», концентрация снята.")
            gone.append(st["conc"]["spell"])
            st["conc"] = None
            st["conc_check"] = None
    return gone


def chase_tire(st, d=1):
    """Истощение в погоне: +1 уровень (−1 — Мастер отменил). Помнится отдельно от обычного: Руководство Мастера, с. 252."""
    if d < 0 and not st["exh_chase"]:
        return
    was = st["exhaustion"]
    st["exhaustion"] = max(0, min(6, was + d))
    st["exh_chase"] = max(0, min(st["exhaustion"], st["exh_chase"] + st["exhaustion"] - was))


def chase_rested(st, ctx, notes):
    """Короткий или долгий отдых целиком снимает истощение, полученное в погоне."""
    n, st["exh_chase"] = min(st.get("exh_chase", 0), st["exhaustion"]), 0
    if n:
        st["exhaustion"] -= n
        notes.append(f"{ctx.name}: истощение после погони прошло (−{n}).")


def tireless(ctx):
    """«Искусный исследователь» следопыта, «Неутомимый» (10): короткий отдых снимает уровень истощения."""
    return MC.lv(ctx.calc, "ranger") >= 10 and "deft_explorer" in ((ctx.calc.get("chosen") or {}).get("tce_ranger") or [])


def rest_rows(calc):
    """Что умения меняют в отдыхе (fx.rest): [{"name", "hd" — прибавка к каждой Кости Хитов, "hd_exh" — каждая Кость снимает
    столько истощения, пока цел счётчик "res", "exh" — столько степеней снимает сам отдых, "on" — short, long или any,
    "back" — ещё столько Костей Хитов возвращает долгий отдых}]."""
    return ((calc or {}).get("fx") or {}).get("rest") or []


def rest_die(st, ctx, first=False):
    """Потрачена Кость Хитов: «Драконье восстановление» снимает и истощение. Счётчик уходит с первой Костью отдыха. → подпись."""
    out = ""
    for r in rest_rows(ctx.calc):
        if not r.get("hd_exh") or not st["exhaustion"]:
            continue
        if r.get("res"):
            sync_resources(st, ctx)
            one = next((x for x in st["resources"] if x.get("key") == r["res"]), None)
            if one and one["cur"] > 0:
                one["cur"] -= 1
                st["rest_exh"] = True
            elif first or not st.get("rest_exh"):
                continue
        st["exhaustion"] = max(0, st["exhaustion"] - r["hd_exh"])
        out += f", истощение −{r['hd_exh']}"
    return out


def rest_more(st, ctx, kind, notes):
    """Конец отдыха: истощение, которое умения снимают сверх обычного, и лишние Кости Хитов."""
    st.pop("rest_exh", None)
    for r in rest_rows(ctx.calc):
        if r.get("on") not in (kind, "any"):
            continue
        if r.get("exh") and st["exhaustion"] and not any(m.get("noexh") for m in st["marks"]):
            st["exhaustion"] = max(0, st["exhaustion"] - r["exh"])
            notes.append(f"{ctx.name}: истощение −{r['exh']} («{r['name']}»).")
        if r.get("back"):
            if len(ctx.dice) > 1:
                MC.rest_back(st, ctx.dice, r["back"])
            else:
                st["hd_used"] = max(0, st["hd_used"] - r["back"])
            notes.append(f"{ctx.name}: Костей Хитов вернулось больше на {r['back']} («{r['name']}»).")


def short_rest(st, ctx, notes):
    sync_resources(st, ctx)
    chase_rested(st, ctx, notes)
    for effect in st.get('ac_effects',[]):
        if effect.get('rounds'): effect['rounds']=max(0,effect['rounds']-600)
    st['ac_effects']=[e for e in st.get('ac_effects',[]) if not e.get('until') and (e.get('rounds') or ac_effects.SPECS[e['key']][2]==0)]
    if race_copy.has(ctx.calc.get('race'),'isetsu','Хрупкий панцирь'): ac_effects.add(st,'brittle-shell')
    st["shock"] = []
    pass_time(st, ctx, 60, notes, rest=True)       # час прошёл: состояния и концентрация со сроком короче
    for r in st["resources"]:
        if r["reset"] == "short":
            r["cur"] = r["max"]
        elif r.get("key") == "power_surge" and r["cur"] == 0:
            r["cur"] = 1
    st["pact_used"] = 0
    st["slots_pick"].pop("pact", None)
    M.end_rest(st, 60)
    if tireless(ctx) and st["exhaustion"] and not any(m.get("noexh") for m in st["marks"]):
        st["exhaustion"] -= 1
        notes.append(f"{ctx.name}: истощение −1 («Неутомимый»).")
    rest_more(st, ctx, "short", notes)
    notes.append(f"{ctx.name}: короткий отдых. Восстановлены ресурсы короткого отдыха"
                 + (" и ячейки договора" if ctx.pact else "") + ".")


def rest_useless(st, ctx, hp0=None):
    """Долгий отдых не даст сил. Книга игрока: преимущества — только с 1 хитом в начале отдыха; упал в ночной стычке и стабилен — отдыхал."""
    hp = current_hp(st, ctx)
    return hp0 == 0 if hp != 0 else hp0 in (0, None) or st["death"]["s"] < 3


def long_rest(st, ctx, notes, minutes=8 * 60, hp0=None):
    """Конец долгого отдыха. minutes — сколько ещё прошло с прошлого сдвига часов (ночь могли прерывать стычкой),
    hp0 — хиты в начале отдыха (turntables/rest_night.py); None — отдых начат и закончен сразу, важны нынешние."""
    if ctx.dead:
        notes.append(f"{ctx.name}: погибшего отдых не восстанавливает.")
        return
    hp = current_hp(st, ctx)
    useless = rest_useless(st, ctx, hp0)
    if useless and hp != 0:             # вылечили уже посреди отдыха: он начался с 0 хитов и сил не даёт
        pass_time(st, ctx, minutes, notes)
        notes.append(f"{ctx.name}: в начале отдыха было 0 хитов — долгий отдых ничего не восстановил.")
        return
    if useless:
        pass_time(st, ctx, minutes, notes)         # часы прошли, но отдыха не было: сроки идут, «до отдыха» — нет
        if st["death"]["s"] >= 3:                  # стабилизированный за 1к4 часа приходит в себя с 1 хитом
            st["hp"], st["death"] = 1, {"s": 0, "f": 0}
            _remove_condition(st, "unconscious")
            notes.append(f"{ctx.name}: в начале отдыха было 0 хитов — долгий отдых ничего не восстановил. "
                         "Стабилизированный, за эти часы пришёл в себя с 1 хитом.")
        else:
            notes.append(f"{ctx.name}: 0 хитов, при смерти — долгий отдых ничего не восстановил. "
                         f"Сначала стабилизируйте (Медицина Сл {ctx.nums['stab_dc']}, лечение), отдых — с хотя бы 1 хитом.")
        return
    sync_resources(st, ctx)
    sick = [m for m in st.get("marks") or [] if m.get("nohp")]          # сточная чума: отдых без хитов, истощение держится
    st["hp"], st["shock"] = hp if sick else None, []
    st['ac_effects'] = [e for e in st.get('ac_effects',[]) if e['key'].startswith('manikin-')]
    if race_copy.has(ctx.calc.get('race'),'isetsu','Хрупкий панцирь'): ac_effects.add(st,'brittle-shell')
    st["temp"] = 0
    st["death"] = {"s": 0, "f": 0}
    _remove_condition(st, "unconscious")
    if (st.get("food") or {}).pop("sick", None):         # испорченная еда: отравлен до утра
        _remove_condition(st, "poisoned")
    st["slots_used"] = {}
    st.pop("bonus_slots", None)
    st["pact_used"] = 0
    st["slots_pick"] = {}
    if len(ctx.dice) > 1:
        MC.rest_back(st, ctx.dice, max(1, ctx.level // 2))
    else:
        st["hd_used"] = max(0, st["hd_used"] - max(1, ctx.level // 2))
    for r in st["resources"]:
        if r.get("key") == "power_surge":
            r["cur"] = min(1, r["max"])
        elif r["reset"] in ("short", "long"):
            r["cur"] = r["max"]
        elif r["reset"] == "zero":                    # копилка: «Эссенция рун»
            r["cur"] = 0
    wait_rest(st)
    st["daily"] = {}
    chase_rested(st, ctx, notes)
    had_exhaustion = st["exhaustion"] > 0 and not any(m.get("noexh") for m in st.get("marks") or [])
    if had_exhaustion:
        st["exhaustion"] -= 1
    rest_more(st, ctx, "long", notes)
    st["conc"] = None
    st["conc_check"] = None
    pass_time(st, ctx, minutes, notes, rest=True)   # ночь прошла: состояния со сроком кончаются
    st["prep_open"] = True
    st.pop("prep_left", None)
    M.end_rest(st, minutes)
    st["toggles"] = {}
    st.pop("overchannel", None)
    fester(st, ctx, notes)
    notes.append(f"{ctx.name}: долгий отдых. " + ("Ячейки и ресурсы восстановлены, хиты нет, " if sick else "Хиты, ячейки и ресурсы восстановлены, ") +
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
        damage(st, ctx, n, after, form.get("crit") if isinstance(form.get("crit"), bool) else None)      # крит называет только код, не запрос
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
        fell = current_hp(st, ctx) and n <= 0
        set_hp(st, ctx, n, after)
        if fell and not current_hp(st, ctx):
            ctx.tell("zero", st, {}, after)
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
            need = ctx.nums["death_dc"]
            got = f"{roll} {'+' if bonus > 0 else '−'} {abs(bonus)} = {roll + bonus}" if bonus else str(roll)
            mark_roll(st, "death", roll, roll == 20 or (roll != 1 and roll + bonus >= need))
            if roll == 20:
                heal(st, ctx, 1, after)
                main.append(f"{name}: спасбросок от смерти, выпало 20! Приходит в себя с 1 хитом")
            else:
                if roll == 1:
                    st["death"]["f"] = min(3, st["death"]["f"] + 2)
                    res = "1: два провала"
                elif roll + bonus < need:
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
                if roll == 1 or roll + bonus < need:
                    ctx.tell("death", st, {"total": 1 if roll == 1 else roll + bonus}, after)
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
        fx = table_seen.SeenEffects(form)           # пишем только то, что изменили в окне
        set_effects(st, ctx, [(k, n if n is None else max(1, min(99999, n))) for k, n in fx.conds(st)], fx.exhaustion(st), after)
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
        die = _int(form.get("die"), 0, 0, 20)
        if len(ctx.dice) > 1:
            used, n = MC.rolls_used(st, ctx.dice), {d["die"]: d["n"] for d in ctx.dice}
            if die in used:
                used[die] = _int(form.get("used"), 0, 0, n[die])
                MC.set_used(st, ctx.dice, used)
                st.pop("hd_back", None)
                main.append(f"{name}: {'тратит' if st['hd_used'] > before else 'возвращает'} кость хитов к{die} → "
                            f"осталось {n[die] - used[die]}/{n[die]}")
        else:
            st["hd_used"] = _int(form.get("used"), 0, 0, ctx.level)
            main.append(f"{name}: {'тратит' if st['hd_used'] > before else 'возвращает'} кость хитов → "
                        f"осталось {ctx.level - st['hd_used']}/{ctx.level}")
    elif op == "hd_back":          # какие кости хитов вернул долгий отдых — решает игрок (мультикласс)
        die = _int(form.get("die"), 0, 0, 20)
        if form.get("done"):
            st.pop("hd_back", None)
        elif MC.back_shift(st, ctx.dice, die):
            main.append(f"{name}: после отдыха вернулись кости хитов: "
                        + ", ".join(f"{r['got']}к{r['die']}" for r in MC.back_view(st, ctx.dice) or [] if r["got"]))
    elif op == "res_add":
        rname = (form.get("name") or "").strip()[:75]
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
            if r["cur"] >= r["max"]:
                st["waits"].pop(r["key"], None)
            main.append(f"{name}: «{r['name']}» {'−' if r['cur'] < before else '+'}{abs(r['cur'] - before)} → {r['cur']}/{r['max']}")
    elif op == "daily_use" and form.get("key") in DAILY:
        key, i = form.get("key"), _int(form.get("idx"), -1, -1, 9)
        rolls = st["daily"].get(key) or []
        if 0 <= i < len(rolls):
            one, r = rolls[i], next((x for x in st["resources"] if x["key"] == key), None)
            one[1] = 0 if one[1] else 1
            if r:
                r["cur"] = max(0, min(r["max"], r["cur"] + (-1 if one[1] else 1)))
            main.append(f"{name}: {DAILY[key][1]} — {DAILY[key][2](one[0])} {'потрачено' if one[1] else 'снова есть'}")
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
