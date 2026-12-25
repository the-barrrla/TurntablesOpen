"""Что homebrew-заклинания делают сами: метки на цели или заклинателе, урон по ходам и плата костями хитов.

MARKS — строка на заклинание: что ложится на существо и на какой срок. Дальше считает сайт: КД, сопротивления, ▲ и ▼, скорость,
добавки к попаданиям, урон в начале или конце хода, повторный спасбросок. Книжные заклинания — turntables/spell_effects.py
и speed_effects.py, числа урона и лечения — turntables/spell_numbers_homebrew.py.

Поля строки:
  to    — "me" (заклинатель) или "t" (отмеченные цели; никого не отметили — он сам);
  on    — когда ложится: "cast" (сразу, по умолчанию), "hit" (атака заклинанием попала), "fail" (спасбросок провален), "hurt" (получен урон);
  mins, rounds или until — срок. until: "start" и "end" — начало и конец следующего хода заклинателя, "turn" — конец этого хода,
          "own" — начало следующего хода самого существа, "own-end" — его конец. Ничего — пока не снимут;
  m     — что даёт: ac, armor [вид, КД], floor (КД не ниже), rf (▲ и ▼, как у меток), pl (числа к броскам), go и spd (скорость),
          resist, immune, weak (виды урона), nm (только немагический), cimm (состояния), hit и hurt (кости к попаданиям — своим
          или по цели), dot (урон по ходам: «2к8 fire», в конце хода — «2к6 necrotic end»), sv (спасбросок в конце хода снимает),
          mhp «amount» (максимум хитов меньше на полученный урон), noheal, nr (без реакций), uses, link (вместе с состоянием);
  up    — {"поле": "кости"} за круг выше; cantrip — кости растут, как у заговора;
  opts  — варианты [(id, подпись, m)]; self — что в то же время ложится на заклинателя;
  note  — напоминание в начале хода; say — своя строка для окна «Действие» вместо собранной.
HD — плата костями хитов: сколько, сколько за круг выше, и что на них бросают (nums).

Подключение: install(app_module) — после speed_effects.py.
"""
import json
import re

from turntables import ac_effects
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import marks as M
from turntables import multiclass as MC
from turntables import subclass_mech as SM
from turntables import tracker as T

BPS = "bludg+pierce+slash"
ENERGY = "acid+cold+fire+force+lightning+thunder"
ALL = "+".join(CR.DTYPE_RU)
KINDS = [(k, CR.DTYPE_RU[k][:1].upper() + CR.DTYPE_RU[k][1:], {"resist": k}) for k in CR.DTYPE_RU]
SIX = [(k, n) for k, n in (("str", "Сила"), ("dex", "Ловкость"), ("con", "Телосложение"), ("int", "Интеллект"), ("wis", "Мудрость"), ("cha", "Харизма"))]

MARKS = {
    # --- защита
    "veil-of-dusk": {"to": "t", "mins": 10, "m": {"ac": 1, "rf": "adv:sk:stealth"}},
    "angelic-guardian": {"to": "t", "mins": 1, "m": {"ac": 2}, "note": "провалили спасбросок Ловкости — можно реакцией повторить, и страж исчезнет"},
    "armored-heart": {"to": "t", "until": "start", "m": {"resist": BPS, "nm": 1}},
    "armored-shell": {"to": "me", "mins": 60, "m": {"armor": ["light", 12]}, "by_level": {2: ["medium", 13], 3: ["medium", 14], 4: ["heavy", 16], 5: ["heavy", 18]},
                      "note": "без владения этим доспехом — помеха на Силу и Ловкость, и колдовать нельзя"},
    "shadow-armor": {"to": "me", "until": "start", "m": {"resist": "radiant"}},
    "protection-from-the-void": {"to": "t", "mins": 10, "m": {"resist": "necrotic+psychic"}, "note": "против магии Пустоты спасброски с преимуществом"},
    "circle-of-wind": {"to": "me", "mins": 480, "m": {}, "note": "против дальнобойных атак оружием КД больше на 2; от жары, газа и паров спасброски с преимуществом"},
    "gear-shield": {"to": "t", "mins": 10, "m": {"ac": 2, "pl": "sv:dex:+2 sv:con:+2"}},
    "benediction": {"to": "t", "mins": 1, "m": {}, "note": "следующий урон можно уменьшить на 1к4, и свет погаснет"},
    "slither": {"to": "me", "mins": 1, "m": {"immune": BPS, "nm": 1, "rf": "adv:sk:stealth"}, "note": "проходите в любую щель; преимущество на Скрытность — в темноте и тусклом свете"},
    "shield-of-star-and-shadow": {"to": "me", "mins": 10, "m": {}, "opts": [("necrotic", "Тень", {"resist": "necrotic"}), ("radiant", "Звёзды", {"resist": "radiant"})]},
    "energy-absorption": {"to": "t", "mins": 1, "m": {"resist": ENERGY}},
    "volley-shield": {"to": "t", "mins": 1, "m": {"ac": 5, "resist": BPS, "nm": 1}, "note": "преуспели в спасброске от вражеского заклинания — оно возвращается к хозяину"},
    "robe-of-shards": {"to": "me", "mins": 1, "m": {"armor": ["light", 14]}, "note": "бонусным действием — металл с павшего врага (КД +1) или взрыв одеяния: 8к6 рубящего всем в 30 футах"},
    "quintessence": {"to": "me", "mins": 1, "m": {"floor": 20, "immune": "necrotic", "cimm": "frightened"}},
    "machine-sacrifice": {"to": "t", "mins": 1, "m": {"immune": ALL, "nm": 1, "cimm": "blinded,charmed,frightened,poisoned,deafened,petrified"}},
    "ringward": {"to": "t", "mins": 60, "m": {}, "opts": KINDS, "note": "внутри кольца спасброски от заклинаний с преимуществом"},
    "shade": {"to": "me", "mins": 10, "m": {}, "note": "вспышки не слепят, помех от солнца нет"},
    # --- движение
    "land-bond": {"to": "t", "mins": 60, "m": {"go": "all:easy"}, "note": "не дать себя сдвинуть или сбить с ног — с преимуществом"},
    "devas-wings": {"to": "t", "mins": 10, "m": {"go": "fly:60h"}, "note": "после действия «Атака» бонусным действием — удар крыльями: 1к6 + модификатор заклинателя, Сила или ничком"},
    "freedom-of-the-winds": {"to": "me", "mins": 10, "m": {"go": "fly:60"}, "note": "на вас напали — реакцией телепорт на 60 футов, и заклинание кончится; не дать себя схватить, опутать, парализовать — с преимуществом"},
    "earthskimmer": {"to": "me", "mins": 1, "m": {"go": "walk:=60 all:easy"}, "note": "после Рывка сбиваете встречных: спасбросок Силы, 4к6 дробящего и ничком"},
    "chaotic-form": {"to": "t", "mins": 10, "m": {"go": "all:easy", "spd": "half"}, "note": "вырваться из захвата Акробатикой — с преимуществом; протекаете в узкий проход"},
    "astral-barrage": {"to": "me", "rounds": 3, "m": {"spd": "-999"}, "note": "действием — камень в новую цель; потратили действие на другое — заклинание кончилось"},
    "gravity-leap": {"to": "me", "mins": 1, "m": {}, "note": "прыжки втрое дальше; раз за ход толчок с места: кто в 5 футах — спасбросок Силы или ничком"},
    # --- свои броски
    "cloak-of-shadow": {"to": "me", "mins": 1, "m": {"rf": "adv:sk:stealth"}, "note": "Скрытность с преимуществом против тех, кто ищет глазами"},
    "song-of-the-forest": {"to": "me", "mins": 10, "m": {"rf": "adv:sk:perception"}, "note": "Восприятие с преимуществом — на слух и только на природе"},
    "blessed-halo": {"to": "me", "mins": 1, "m": {"rf": "adv:ab:cha"}, "note": "Харизма с преимуществом — против тех, кто в свете нимба; действием лечите из запаса в 10 хитов"},
    "bolstering-brew": {"to": "t", "mins": 480, "m": {"cimm": "frightened"}, "opts": [("str", "Проверки Силы", {"rf": "adv:sv:con adv:ab:str"}),
                                                                                   ("cha", "Проверки Харизмы", {"rf": "adv:sv:con adv:ab:cha"})]},
    "inspiring-speech": {"to": "t", "mins": 60, "m": {"pl": "atk:+1", "temp": "mod"}, "note": "спасброски от очарования и испуга — с преимуществом"},
    "flickering-fate": {"to": "t", "until": "start", "m": {"rf": "adv:atk adv:ab adv:sv"}, "note": "у тех, кто провалил спасбросок Мудрости, атаки по вам с помехой"},
    "shifting-the-odds": {"to": "me", "mins": 10, "m": {"rf": "adv:atk adv:ab", "uses": 1}, "then": {"rf": "dis:atk dis:ab", "uses": 1},
                          "say": "следующая атака — с преимуществом, та, что за ней, — с помехой. Потратили удачу на проверку — снимите метку сами"},
    "winding-key": {"to": "t", "mins": 1, "m": {}, "note": "в каждый ход — ещё одно действие или ещё одно перемещение"},
    "heavenly-crown": {"to": "me", "mins": 1, "m": {}, "note": "бонусным действием: союзник в 30 футах реакцией бьёт вблизи и проходит половину скорости"},
    # --- удары оружием
    "kobolds-fury": {"to": "t", "until": "own", "m": {"rf": "adv:atk:melee", "hit": {"dice": "2к8", "when": "melee1"}}, "note": "2к8 — первому, кого ранили, и только если он крупнее"},
    "hoarfrost": {"to": "me", "mins": 1, "cantrip": True, "m": {"hit": {"dice": "1к4", "dt": "cold", "when": "melee"}, "uses": 1}},
    "draconic-smite": {"to": "me", "mins": 1, "up": {"hit": "1к6"}, "m": {"hit": {"dice": "1к6", "dt": "cold", "when": "melee"}, "uses": 1},
                       "note": "вместе с ударом — дыхание дракона: до четырёх существ в 30 футах от цели, спасбросок Телосложения"},
    "wilting-smite": {"to": "me", "mins": 1, "m": {"hit": {"dice": "2hd", "dt": "necrotic", "when": "melee"}, "uses": 1}, "note": "после удара у цели раунд нет сопротивлений"},
    "sense-lifeblood": {"to": "me", "mins": 1, "m": {"hit": {"dice": "2hd"}}, "note": "добавка — только по тем, у кого осталась половина хитов или меньше"},
    "nether-weapon": {"to": "t", "mins": 60, "up": {"hit": "1к6"}, "m": {"hit": {"dice": "2к6", "dt": "necrotic"}}, "note": "раненый этим оружием не лечится до начала вашего следующего хода"},
    "souleater": {"to": "t", "mins": 60, "m": {"hit": {"dice": "2к8", "dt": "necrotic"}}, "note": "бонусным действием — погасить вспышкой: 2к8, спасбросок Телосложения, вам половина урона провалившихся"},
    "heart-seeking-arrow": {"to": "me", "mins": 1, "up": {"hit": "1к6"}, "m": {"hit": {"dice": "6к6", "when": "ranged"}, "uses": 1}, "note": "промах — половина этих костей; не нежить и не конструкты"},
    "insightful-maneuver": {"to": "t", "until": "turn", "m": {"rf": "adv:by"}},
    # --- на враге: спасбросок провален
    "undermine-armor": {"to": "t", "on": "fail", "mins": 1, "m": {"ac": -2}},
    "bad-timing": {"to": "t", "on": "fail", "mins": 10, "m": {"rf": "dis:atk dis:ab", "uses": 1},
                   "say": "провал — первая атака за 10 минут с помехой. Ушло на проверку — снимите метку сами"},
    "confound-senses": {"to": "t", "on": "fail", "mins": 10, "m": {"spd": "half", "rf": "dis:atk:ranged"}, "note": "дорогу не находит, на развилке идёт наугад"},
    "compelling-fate": {"to": "t", "on": "fail", "until": "start", "m": {"rf": "adv:by"}, "note": "заклинатель идёт следом и реакцией даёт +2 тому, кого вы атакуете"},
    "scale-rot": {"to": "t", "on": "fail", "mins": 1, "m": {"rf": "adv:all", "noheal": 1}, "note": "действием — повторить спасбросок Телосложения"},
    "spin": {"to": "t", "on": "fail", "mins": 1, "m": {"sv": "wis"}, "note": "вертится на месте; остановились после раунда и дольше — ещё раунд помеха на атаки и проверки"},
    "gremlins": {"to": "t", "on": "fail", "mins": 1, "up": {"dot": "1к8"}, "m": {"rf": "dis:atk dis:ab dis:sv", "dot": "3к8 force"}},
    "afflict-line": {"to": "t", "on": "fail", "m": {}, "opts": [(k, n, {"rf": f"dis:ab:{k} dis:sv:{k}"}) for k, n in SIX]},
    "drown": {"to": "t", "on": "fail", "mins": 1, "m": {}, "note": "задыхается и не говорит; действием — откашляться: спасбросок Силы"},
    "black-hand": {"to": "t", "on": "hit", "mins": 1, "m": {"rf": "dis:ab:str,dex,con dis:sv:str,dex,con dis:atk", "sv": "con"},
                   "self": {"rf": "adv:ab:str,dex,con adv:sv:str,dex,con adv:atk"}},
    "bitter-chains": {"to": "t", "on": "hit", "mins": 1, "m": {"spd": "half", "rf": "dis:atk dis:ab:dex dis:sv:dex"},
                      "note": "прошли больше 5 футов за ход — 3к6 колющего; действием вырваться: Сила или Ловкость"},
    "shadow-blindness": {"to": "t", "on": "hit", "until": "start", "m": {}, "note": "тёмное зрение не действует"},
    # --- на враге: вместе с уроном или состоянием
    "shadow-bite": {"to": "t", "on": "fail", "until": "start", "m": {"spd": "half"}},
    "biting-frost": {"to": "t", "on": "fail", "mins": 1, "m": {"spd": "half", "rf": "dis:atk dis:ab", "dot": "4к8 cold"}, "note": "в начале хода — спасбросок Телосложения; третий успех снимает холод"},
    "rolling-thunder": {"to": "t", "on": "fail", "mins": 1, "up": {"dot": "1к8"}, "m": {"spd": "half", "dot": "2к8 thunder", "link": "deafened"}},
    "maiden-of-bones": {"to": "t", "on": "fail", "mins": 1, "m": {"dot": "3к6 pierce", "link": "restrained"}, "note": "недееспособны и за полным укрытием; у девы КД 14 и 80 хитов"},
    "tree-strike": {"to": "t", "on": "fail", "mins": 1, "m": {"dot": "2к8 bludg", "link": "restrained"}, "note": "действием вырваться: Сила или Ловкость"},
    "engulfing-thorns": {"to": "t", "on": "fail", "mins": 1, "m": {"dot": "2к6 pierce", "link": "restrained"}, "note": "лозы тащат на 5 футов; действием вырваться: Сила или Ловкость"},
    "icy-grasp-of-the-void": {"to": "t", "on": "fail", "mins": 1, "m": {"link": "restrained"}, "note": "в начале хода — степень истощения"},
    "spray-of-thorn": {"to": "t", "on": "fail", "until": "start", "m": {"hurt": {"dice": "1к6", "dt": "pierce", "when": "weapon"}}},
    "flash-fever": {"to": "t", "on": "fail", "mins": 1, "m": {}, "note": "лихорадка: 1к6 огнём, дальше заклинатель реакцией — каждый раз на 1к6 больше; действием повторить спасбросок Телосложения"},
    "consumption": {"to": "t", "on": "hurt", "mins": 1, "m": {"sv": "con"}, "note": "провалили спасбросок в конце хода — ещё одна кость хитов заклинателя"},
    "mortality": {"to": "t", "on": "fail", "mins": 1, "m": {"hurt": {"dice": "1к4", "dt": "necrotic", "when": "any"}, "mhp": "amount"},
                  "note": "считается гуманоидом, сопротивлений и иммунитетов нет"},
    "destructive-resonance": {"to": "t", "on": "hurt", "until": "own", "m": {"nr": 1}},
    "frozen-razors": {"to": "t", "on": "hurt", "until": "own", "m": {"spd": "half"}},
    "spinning-axes": {"to": "t", "on": "hurt", "mins": 1, "m": {"dot": "2к6 necrotic end"}, "note": "кровь остановят Медицина действием или магическое лечение; нежить и конструкты не кровоточат"},
    "pummelstone": {"to": "t", "on": "hurt", "until": "own-end", "m": {"die": "−к4"}},
    "ray-of-life-suppression": {"to": "t", "on": "hurt", "m": {"mhp": "amount"}, "note": "максимум хитов вернёт отдых или «Высшее восстановление»"},
    # --- чужая вечная жизнь
    "steal-immortality": {"to": "me", "m": {"resist": BPS, "nm": 1, "cimm": "poisoned"}, "opts": [
        ("celestial", "Небожитель", {"resist": BPS + "+radiant+necrotic", "nm": BPS, "go": "fly:60"}),
        ("elemental", "Элементаль", {"resist": BPS + "+acid+cold+fire+lightning+thunder", "nm": BPS}),
        ("fey", "Фея", {"note": "бонусным действием — невидимость до начала следующего хода или телепорт на 60 футов"}),
        ("fiend", "Исчадие", {"resist": BPS + "+cold+fire", "nm": BPS, "go": "fly:60"}),
        ("undead", "Нежить", {"immune": "necrotic", "cimm": "poisoned,charmed,frightened"})],
        "note": "упали до 0 хитов — снова прежнее существо, и хитов столько, сколько записано"},
}
# n — сколько костей хитов; more — ещё за каждый круг ячейки выше; nums — что на них бросают («hd» — все потраченные)
HD = {
    "crimson-lash": {"n": 1, "nums": {"dmg": "hd+мод", "dt": "necrotic", "when": "hit"}},
    "consumption": {"n": 1, "nums": {"dmg": "hd"}},
    "blood-rush": {"n": 1, "more": 1, "nums": {"heal": "hd+мод"}},
    "theft-of-vitae": {"n": 2, "nums": {"dmg": "hd", "dt": "necrotic"}},
    "sanguine-shield": {"n": 2},
    "wilting-smite": {"n": 2, "nums": {"dmg": "hd", "dt": "necrotic", "when": "hit"}},
    "sense-lifeblood": {"n": 2, "nums": {"dmg": "hd", "when": "hit"}},
    "sanguine-poppet": {"n": 3, "more": 1, "nums": {"dmg": "hd", "dt": "necrotic"}},
    "blood-bond": {"n": 3},
    "reanimate": {"n": 3},
    "circle-of-scarlet": {"n": 4, "nums": {"dmg": "hd", "dt": "necrotic", "keep": True}},
    "dark-sacrament": {"n": 4, "nums": {"dmg": "4к8+hd"}},
    "mortality": {"n": 5, "nums": {"dmg": "hd"}},
    "heartseeker": {"n": 6, "nums": {"dmg": "hd", "dt": "pierce"}},
    "red-rain": {"n": 8},
    "creeping-death": {"n": 8},
    "steal-immortality": {"n": 9},
}
ROW = re.compile(r"^(\d+)к(\d+)")


# ------------------------------------------------------------------ числа
def die_of(calc):
    """Кость хитов героя: самая крупная, у мультикласса их несколько."""
    dice = MC.calc_dice(calc or {})
    return max((d["die"] for d in dice), default=8)


def hd_cost(sid, over=0):
    e = HD.get(sid)
    return e["n"] + e.get("more", 0) * max(0, over) if e else 0


def hd_nums(sid, nums, calc):
    """Числа окна «Действие» у заклинаний крови: «2hd» — кости хитов этого героя."""
    e = HD.get(sid) or {}
    if not e.get("nums") or not calc:
        return nums
    die, out = die_of(calc), dict(nums or {})
    for k, v in e["nums"].items():
        out[k] = v.replace("hd", f"{e['n']}к{die}") if isinstance(v, str) else v
    if e.get("more"):
        out["up"] = f"1к{die}"
    return out


def _more(dice, plus, n):
    """«2к6» и «1к6» за круг, n кругов → «4к6»."""
    a, b = ROW.match(dice), ROW.match(plus)
    return f"{int(a[1]) + int(b[1]) * n}к{a[2]}{dice[a.end():]}" if a and b and a[2] == b[2] and n > 0 else dice


def spec(e, opt="", over=0, level=1, die=8, lv=0):
    """Что даёт заклинание с учётом варианта, круга ячейки, уровня героя (заговоры) и его кости хитов."""
    m = dict(e["m"])
    pick = next((o for o in e.get("opts") or () if o[0] == opt), None) or (e["opts"][0] if e.get("opts") else None)
    if pick:
        m.update(pick[2], title=pick[1])
    if e.get("by_level"):
        m["armor"] = next((v for k, v in sorted(e["by_level"].items(), reverse=True) if lv >= k), m["armor"])
    for k in ("hit", "hurt"):
        if m.get(k):
            m[k] = h = dict(m[k])
            h["dice"] = re.sub(r"(\d+)hd", lambda x: f"{x[1]}к{die}", h["dice"])
            if (e.get("up") or {}).get(k):
                h["dice"] = _more(h["dice"], e["up"][k], over)
            if e.get("cantrip"):
                n = 1 + sum(level >= x for x in (5, 11, 17))
                h["dice"] = f"{n}{h['dice'][1:]}"
    if (e.get("up") or {}).get("dot"):
        m["dot"] = _more(m["dot"], e["up"]["dot"], over)
    return m


# ------------------------------------------------------------------ слова
def _span(e):
    n, r = e.get("mins"), e.get("rounds")
    return {"start": "до начала вашего следующего хода", "end": "до конца вашего следующего хода", "turn": "до конца этого хода",
            "own": "до начала следующего хода цели", "own-end": "до конца следующего хода цели"}.get(e.get("until")) or \
        (f"на {r} раунда" if r else "" if not n else "на минуту" if n == 1 else f"на {n} минут" if n < 60 else "на час" if n == 60 else
         f"на {n // 60} часов" if n < 1440 else "на сутки")


def gives(m):
    """Что даёт метка, словами: КД, сопротивления, броски, скорость, урон по ходам."""
    out = SM.tm_text({k: v for k, v in m.items() if k not in ("sv", "hit", "hurt")})
    if m.get("armor"):
        kind, n = m["armor"]
        out.insert(0, f"КД {n}" + {"light": " + Ловкость", "medium": " + Ловкость, не больше 2", "heavy": ""}[kind])
    if m.get("floor"):
        out.insert(0, f"КД не ниже {m['floor']}")
    full = lambda x: x.replace(SM.dtypes_text(ALL), "любой")      # noqa: E731
    out = [full(x) + (" (кроме магического)" if m.get("nm") and x.startswith(("сопротивление", "иммунитет к урону")) else "") for x in out]
    if m.get("rf"):
        toks = m["rf"].split()
        out += [word for tok, word in (("adv:by", "ваши атаки по цели с преимуществом"), ("adv:all", "атаки по цели с преимуществом")) if tok in toks]
        if [t for t in toks if t not in ("adv:by", "adv:all")]:
            out.append(SM.rf_text(" ".join(t for t in toks if t not in ("adv:by", "adv:all"))))
    if m.get("go"):
        out.append(SM.S.words(m["go"]))
    if m.get("spd"):
        out.append("скорость вдвое меньше" if m["spd"] == "half" else "скорость 0" if m["spd"] == "-999" else f"скорость {m['spd']} фт.")
    for k, word in (("hit", "попадания сильнее на "), ("hurt", "каждое попадание по цели сильнее на ")):
        if m.get(k):
            out.append(word + SM.hit_text(m[k]))
    if m.get("dot"):
        dice, dt, *end = m["dot"].split()
        out.append(f"{dice} {CR.DTYPE_IN[dt]} в {'конце' if end else 'начале'} каждого хода цели")
    if m.get("die"):
        out.append(f"{m['die'].replace('к', '1к')} к следующей атаке")
    if m.get("mhp"):
        out.append("максимум хитов меньше на полученный урон")
    if m.get("temp"):
        out.append("временные хиты — ваш модификатор")
    if m.get("noheal"):
        out.append("лечиться нельзя")
    if m.get("nr"):
        out.append("без реакций")
    if m.get("uses") and m.get("hit"):
        out.append("на один удар")
    if m.get("sv"):
        out.append(f"спасбросок {T.SAVE_ABILITIES[m['sv']]} в конце хода снимает")
    return out


def _of_hd(n):
    return f"{n} {'кость' if n == 1 else 'кости' if n < 5 else 'костей'} хитов"


def said(sid):
    """Строка «Сайт сделает сам» окна «Действие» — или пусто."""
    e, h, bits = MARKS.get(sid), HD.get(sid), []
    if h:
        bits.append(f"потратит {_of_hd(h['n'])}" + (", и ещё по одной за круг выше" if h.get("more") else ""))
    if e:
        got = e.get("say")
        if not got:
            what = gives(spec(dict(e, opts=None)))
            if e.get("opts") and not what:
                what = ["одно из того, что ниже"]
            text = "; ".join(what) or e.get("note") or ""
            got = {"fail": "провал — ", "hit": "попадание — ", "hurt": "раненому — "}.get(e.get("on"), "") + text
            got += (" — " if what else ". Сайт напомнит об этом в начале хода — ") + _span(e) if _span(e) else ""
        bits.append(got)
    if not bits:
        return ""
    conc = e and D.SPELLS_BY_ID[sid].get("concentration") and (e.get("mins") or e.get("rounds"))
    return "; ".join(bits).rstrip(". ") + (", пока держится концентрация." if conc else ".")


def _effect(sid):
    from turntables import spell_numbers as SN
    n = hd_nums(sid, SN.AUTO.get(sid), {"dice": [{"die": 8, "n": 1}], "level": 1}) if sid in HD else SN.AUTO.get(sid) or {}
    return "none" if (n or {}).get("when") else "damage" if (n or {}).get("dmg") else "heal" if (n or {}).get("heal") else "none"


def hints():
    """Подсказки окна «Действие» — той же формы, что у книжных заклинаний (a.spell_hints)."""
    return {sid: {"effect": _effect(sid), "text": said(sid), "restore": None, "energy": False, "amount": None,
                  "go": [[o[0], o[1] + (f": {', '.join(gives(o[2]))}" if gives(o[2]) else "")] for o in MARKS[sid]["opts"]] if (MARKS.get(sid) or {}).get("opts") else None}
               | ({"hd": [HD[sid]["n"], HD[sid].get("more", 0), D.SPELLS_BY_ID[sid]["level"]]} if sid in HD else {}) for sid in dict.fromkeys([*MARKS, *HD])}


# ------------------------------------------------------------------ движок
def install(a):
    def cb_of(cid, key):
        """Номер участника боя по ключу существа — или None, когда боя нет."""
        kind, _, ref = (key or "").partition(":")
        if not ref.isdigit():
            return None
        db = a.get_db()
        if kind == "en":
            return int(ref)
        row = db.execute("SELECT cb.id FROM combatants cb JOIN combats c ON c.id = cb.combat_id WHERE c.campaign_id = ? AND cb.kind = ? AND cb.ref_id = ?",
                         (cid, kind, int(ref))).fetchone()
        return row["id"] if row else None

    def until_of(e, who, target):
        """Срок «до хода»: чей ход и какой его край; без боя — один раунд."""
        u = e["until"]
        cb = target if u.startswith("own") else who
        if not cb:
            return {"rounds": 1}
        when = {"turn": "end", "start": "start", "end": "end", "own": "start", "own-end": "end"}[u]
        return {"until": {"who": f"cb:{cb}", "when": when, "skip": 1 if u == "end" else 0}}

    def wipe(st, sid):
        for m in [m for m in st.get("marks") or [] if m.get("sp") == sid]:
            M.remove(st, m["id"])
        ac_effects.sweep(st)

    def lay(st, sid, e, m, c, tkey, amount=0):
        """Метка заклинания на существе и всё, что она даёт. Эффекты одного заклинания не складываются — остаётся последнее."""
        sp, src = D.SPELLS_BY_ID[sid], c["actor"]
        wipe(st, sid)
        kw = {}
        if e.get("until"):
            kw.update(until_of(e, c["a_cb"], cb_of(c["cid"], tkey)))
        elif e.get("rounds"):
            kw["rounds"] = e["rounds"]
        elif e.get("mins"):
            wt = a.get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (c["cid"],)).fetchone()["world_time"]
            kw.update(rounds=e["mins"] * 10, mins=e["mins"], ends=wt + e["mins"] if wt is not None else None)
        if sp.get("concentration") and not (e.get("until") or "").startswith("own"):
            kw["conc"] = {"src": src, "spell": sp["name"]}
        kw = {k: v for k, v in kw.items() if v is not None}
        name = sp["name"] + (f": {m['title'].lower()}" if m.get("title") else "")
        if m.get("die"):          # «−1к4 к следующей атаке» — кость, которую спросит окно броска
            M.add(st, "die", f"{sp['name']} ({m['die']})", die=m["die"].lstrip("−+"), scope="atk", neg=1 if m["die"].startswith("−") else None, uses=1,
                  sp=sid, src=src, src_name=c["a_pub"], **kw)
            return
        note = m.get("note") or e.get("note")
        main = {"rf": SM.rf_of(m), "go": m.get("go"), "spd": m.get("spd"), "pl": m.get("pl"), "dot": m.get("dot"), "nr": m.get("nr"), "uses": m.get("uses"),
                "on": m.get("link"), "note": note, "mhp": -abs(amount) if m.get("mhp") and amount else None,
                "sv": f"{m['sv']}:{c['dc']}:end" if m.get("sv") and c.get("dc") else None}
        M.add(st, "spell", name, sp=sid, src=src, src_name=c["a_pub"], same=False, **{k: v for k, v in main.items() if v is not None}, **kw)
        for key, more in (("resist", {}), ("immune", {"imm": 1}), ("weak", {"vul": 1})):
            ids = [t for t in (m.get(key) or "").split("+") if t]
            soft = set(m["nm"].split("+")) if isinstance(m.get("nm"), str) else set(ids) if m.get("nm") else set()          # только немагический урон
            for part, nm in (([t for t in ids if t in soft], 1), ([t for t in ids if t not in soft], None)):
                if part:
                    M.add(st, "resist", sp["name"], dt="+".join(part), sp=sid, src=src, same=False, **({"nm": nm} if nm else {}), **more, **kw)
        for key, on in (("custom", m.get("ac")), ("spell-floor", m.get("floor")), (f"spell-{(m.get('armor') or [''])[0]}", (m.get("armor") or [0, 0])[1])):
            if on:
                ac_effects.add(st, key, value=int(on), label=sp["name"], rounds=kw.get("rounds") or 0, source=f"{src}#{sid}")

    def heal_stop(st):
        m = next((x for x in st.get("marks") or [] if x["k"] == "spell" and ((MARKS.get(x.get("sp") or "") or {}).get("m") or {}).get("noheal")), None)
        return (m.get("t") or "").split(":")[0] if m else ""

    def told(e, m, name, pub):
        words = ", ".join(gives(m)) or ("помечает цель" if e["to"] == "t" else "действует")
        return f"{pub}: «{name}» — {words}{' ' + _span(e) if _span(e) else ''}."

    def shape(sid, f, level, actor_ctx):
        e = MARKS[sid]
        lv = level or D.SPELLS_BY_ID[sid]["level"]
        return spec(e, (f or {}).get("go_opt", ""), lv - D.SPELLS_BY_ID[sid]["level"], getattr(actor_ctx, "level", 1) or 1, die_of(getattr(actor_ctx, "calc", None)), lv)

    # -------------------------------------------------------------- окно «Действие»: сразу и по попаданию
    prev_speed = a.spell_speed

    def spell_speed(cid, sp, f, level, actor_key, actor, target_keys, names, snap, notes, miss=(), nums=None):
        prev_speed(cid, sp, f, level, actor_key, actor, target_keys, names, snap, notes)
        e = MARKS.get(sp)
        if not e or e.get("on") == "hurt":
            return
        on, nums = e.get("on", "cast"), nums or {}
        name, m = D.SPELLS_BY_ID[sp]["name"], shape(sp, f, level, actor[1])
        saved = set(f.getlist("saved")) if hasattr(f, "getlist") else set()
        keys = [k for k in dict.fromkeys(target_keys) if k in names and k not in miss and not (on == "fail" and k in saved)]
        if e["to"] == "me":
            keys = [actor_key]
        elif not keys and on == "cast":
            keys = [actor_key]
        c = {"cid": cid, "actor": actor_key, "a_pub": actor[4], "a_cb": actor[5] or cb_of(cid, actor_key), "dc": nums.get("dc")}
        for key in keys:
            subj = actor if key == actor_key else a.subject_by_key(key, cid, snap)
            if not subj:
                continue
            st, ctx, save, _gm, pub, _cb = subj
            lay(st, sp, e, m, c, key)
            if m.get("temp") == "mod" and (nums.get("mod") or 0) > 0:
                T.apply(st, ctx, a._OpForm(op="temp", n=nums["mod"]), notes)
            save()
            notes.append(told(e, m, name, pub))
        if e.get("self") and keys:
            lay(actor[0], sp, dict(e, note=""), e["self"], c, actor_key)
            actor[2]()
            notes.append(told(e, e["self"], name, actor[4]))

    # -------------------------------------------------------------- после урона цели
    prev_after = a.spell_after

    def spell_after(c, tkey, st, ctx, pub, effect, amount, half, notes):
        prev_after(c, tkey, st, ctx, pub, effect, amount, half, notes)
        sid = (c or {}).get("hb")
        e = MARKS.get(sid or "")
        if e and effect == "damage" and amount:
            m = shape(sid, c["f"], c["lvl"], None)
            lay(st, sid, e, m, dict(c, dc=((c.get("opts") or {}).get("spell_attack") or {}).get("dc")), tkey, amount)
            notes.append(told(e, m, c["name"], pub))

    # -------------------------------------------------------------- групповой спасбросок
    prev_save = a.spell_on_save

    def spell_on_save(gs, cid, key, ok, st, ctx, pub, notes, amount):
        prev_save(gs, cid, key, ok, st, ctx, pub, notes, amount)
        sid = gs.get("sp")
        e = MARKS.get(sid)
        if not e or e.get("on") not in ("fail", "hurt") or (ok if e["on"] == "fail" else not amount):
            return
        actor = gs.get("actor") or ""
        got = gs.get("hbm") or {}
        m = spec(e, got.get("opt", ""), got.get("over", 0))
        lay(st, sid, e, m, {"cid": cid, "actor": actor, "a_pub": gs.get("actor_name") or "", "a_cb": cb_of(cid, actor), "dc": gs.get("dc")}, key, amount or 0)
        notes.append(told(e, m, D.SPELLS_BY_ID[sid]["name"], pub))

    # -------------------------------------------------------------- начало заклинания: круг, вариант, кости хитов
    prev_cast = a.spell_cast

    def spell_cast(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap):
        """Урон по цели без группового спасброска приходит в spell_after — ему нужны заклинание, круг и заклинатель."""
        c = prev_cast(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap)
        if (MARKS.get(src_spell) or {}).get("on") != "hurt":
            return c
        lvl = int(slot) if str(slot).isdigit() else opts["pact"]["level"] if slot == "pact" and opts.get("pact") else D.SPELLS_BY_ID[src_spell]["level"]
        return dict(c or {"sp": "", "heal_max": None}, hb=src_spell, name=D.SPELLS_BY_ID[src_spell]["name"], f=f, cid=cid, opts=opts, actor=actor_key,
                    a_pub=a_pub, a_cb=a_cb, lvl=lvl)

    def spell_blood(sp, slot, way, opts, st, ctx, spends, problems):
        """Магия крови: списать кости хитов. Повтор под своей концентрацией уже оплачен."""
        again = sp["level"] and not slot and not way and str((st.get("conc") or {}).get("spell") or "").lower() == sp["name"].lower()
        if sp["id"] not in HD or again:
            return
        lvl = int(slot) if str(slot).isdigit() else opts["pact"]["level"] if slot == "pact" and opts.get("pact") else sp["level"]
        need, base = hd_cost(sp["id"], lvl - sp["level"]), hd_cost(sp["id"])
        have = a.hd_left(ctx.calc, st)
        spent, err = a.spend_resource(st, ctx, "hd", max(base, min(need, have)))          # сверх обязательных — сколько осталось
        (problems if err else spends).append(f"«{sp['name']}» берёт {_of_hd(base)}. {err}" if err else spent)

    def spell_save_note(gid, sid, f, level, ctx):
        """Групповой спасбросок ждёт бросков: запомнить вариант, круг и кость хитов до «Применить»."""
        e = MARKS.get(sid)
        if not gid or not e or e.get("on") not in ("fail", "hurt"):
            return
        db = a.get_db()
        row = db.execute("SELECT data FROM group_saves WHERE id = ?", (gid,)).fetchone()
        gs = json.loads(row["data"])
        gs["hbm"] = {"opt": f.get("go_opt", ""), "over": max(0, (level or 0) - D.SPELLS_BY_ID[sid]["level"])}
        db.execute("UPDATE group_saves SET data = ? WHERE id = ?", (json.dumps(gs, ensure_ascii=False), gid))

    a.spell_cast, a.spell_blood, a.spell_save_note = spell_cast, spell_blood, spell_save_note
    a.spell_speed, a.spell_after, a.spell_on_save = spell_speed, spell_after, spell_on_save

    # -------------------------------------------------------------- удача на одну атаку
    prev_help = a.use_help_marks

    def use_help_marks(st, reason_ids):
        """Бросок атаки записан: метка «на первую атаку» потрачена, у «Подмены удачи» следом идёт помеха."""
        prev_help(st, reason_ids)
        for m in [m for m in st.get("marks") or [] if m["k"] == "spell" and m.get("uses") and re.search(r"(adv|dis):atk", m.get("rf") or "")]:
            then = (MARKS.get(m.get("sp") or "") or {}).get("then")
            if then and m["rf"] != then["rf"]:
                m["rf"] = then["rf"]
            else:
                M.remove(st, m["id"])

    a.use_help_marks = use_help_marks

    # -------------------------------------------------------------- отсчёт «на 1 минуту» без своей метки — не здесь
    prev_timer = a.spell_timer

    def spell_timer(cid, spell_id, *args):
        """Метка ложится по попаданию или провалу: промах и удачный спасбросок отсчёта не оставляют."""
        if (MARKS.get(spell_id) or {}).get("on", "cast") == "cast":
            prev_timer(cid, spell_id, *args)

    a.spell_timer = spell_timer
    base_block = T.heal_block
    T.heal_block = lambda st: base_block(st) or heal_stop(st)
