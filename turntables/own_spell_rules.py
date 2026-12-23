"""Особые правила своих заклинаний: то, что сайт сделает сам в окне «Действие».

Мастер собирает правила из готового списка (KINDS): у каждого одно-два поля и необязательное условие «только на…»
(тип существа: нежить, конструкты…; герои и НПС — гуманоиды). Правила хранятся в данных своего заклинания
(own_spells, поле rules) и попадают в запись заклинания (D.SPELLS_BY_ID[id]["rules"]).

Правила работают через те же крючки окна «Действие», что и справочные заклинания с автоматикой
(turntables/spell_effects.py): spell_cast → spell_instead (порог и запас хитов — вместо урона) → урон или лечение →
spell_after (метки, КД, кости, прах, запрет лечения, вампиризм) → spell_finish (лечение заклинателя); групповой
спасбросок — spell_on_save по каждой цели и spell_saves_done после всех (вампиризм: лечение заклинателя одним разом);
начало хода — fire_turn_event («Каждый ход»). Справочные заклинания этот модуль не
трогает: их крючки зовутся как раньше.

Метки своих заклинаний — k="spell", sp="own-<n>:<что>": :res и :imm — защита (dt), :ci — иммунитет к состояниям,
:temp и :heal — «Каждый ход» (add — сколько), :maxhp — прибавка к максимуму (tracker.MAXHP_SPELLS), :noheal — не
лечится (tracker.heal_block). Срок — по длительности заклинания; с концентрацией — пока заклинатель держит её.

Подключение: install(app_module) из own_spells.install; publish(...) зовёт own_spells.sync.
"""
import re

from turntables import ac_effects
from turntables import bestiary as B
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import marks as M
from turntables import spell_numbers as SN
from turntables import tracker as T
from turntables.spell_effects import cname, has_cond, put_mark
from turntables.spell_numbers_data import PARTS2          # второй вид урона справочных: «на основе» подставляет его сам

PREFIX = "own-"
MAX_RULES = 8
# правило: (id, название, что делает — подсказка в окне создания)
KINDS = [
    ("ac", "КД на время", "±N к КД целей, как «Щит веры» или «Замедление»."),
    ("die", "Кость к броскам", "кость к атакам, спасброскам или проверкам, как «Благословение» или «Порча»."),
    ("defense", "Защита от урона", "сопротивление или иммунитет к виду урона, как «Защита от энергии»."),
    ("condimm", "Иммунитет к состоянию", "цель не получает состояние, как испуг под «Героизмом»."),
    ("condcure", "Снять состояние", "снимает состояние с цели, как «Малое восстановление»."),
    ("threshold", "Порог хитов", "у цели N хитов или меньше — смерть или состояние, как «Слово силы: смерть»."),
    ("pool", "Запас хитов", "выпавшее на костях — запас: состояние ложится на целей по возрастанию хитов, как «Усыпление»."),
    ("drain", "Вампиризм", "заклинатель лечится на часть нанесённого урона, как «Прикосновение вампира»."),
    ("turn", "Каждый ход", "временные хиты или +хиты в начале хода цели, как «Героизм» и «Регенерация»."),
    ("maxhp", "Прибавка к максимуму хитов", "максимум и текущие хиты целей растут, как от «Подмоги»."),
    ("dust", "В прах при 0 хитов", "цель, у которой после урона 0 хитов, обращается в прах, как от «Распада»."),
    ("noheal", "Цель не может лечиться", "после урона — до начала вашего следующего хода, как «Леденящее прикосновение»."),
]
KIND_IDS = {k for k, _, _ in KINDS}
KIND_NAMES = {k: n for k, n, _ in KINDS}
DICE = ("к4", "к6", "к8", "к10", "к12")
SCOPES = {"atk-save": "к атакам и спасброскам", "atk": "к атакам", "save": "к спасброскам", "check": "к проверкам",
          "any": "к любому броску"}
TYPES = {k: n.lower() for k, n in B.TYPE_FILTER if k}
LASTING = {"ac", "die", "defense", "condimm", "turn", "maxhp"}       # правила со сроком — подсказке нужен срок заклинания
# «Сделать своё на основе» справочного: правила, которые повторяют его автоматику (дальше Мастер меняет числа)
PRESETS = {
    "power-word-kill": [{"k": "threshold", "n": 100, "then": "kill"}],
    "power-word-stun": [{"k": "threshold", "n": 150, "then": "stunned"}],
    "sleep": [{"k": "pool", "cond": "unconscious"}],
    "color-spray": [{"k": "pool", "cond": "blinded"}],
    "vampiric-touch": [{"k": "drain", "part": "half"}],
    "enervation": [{"k": "drain", "part": "half"}],
    "heroism": [{"k": "turn", "mode": "temp", "n": 3}, {"k": "condimm", "cond": "frightened"}],
    "regenerate": [{"k": "turn", "mode": "heal", "n": 1}],
    "aid": [{"k": "maxhp", "n": 5, "up": 5}],
    "disintegrate": [{"k": "dust"}],
    "chill-touch": [{"k": "noheal"}],
    "bless": [{"k": "die", "die": "к4", "scope": "atk-save", "neg": False}],
    "bane": [{"k": "die", "die": "к4", "scope": "atk-save", "neg": True}],
    "guidance": [{"k": "die", "die": "к4", "scope": "check", "neg": False}],
    "resistance": [{"k": "die", "die": "к4", "scope": "save", "neg": False}],
    "shield-of-faith": [{"k": "ac", "n": 2}],
    "slow": [{"k": "ac", "n": -2}],
    "haste": [{"k": "ac", "n": 2}],
    "warding-bond": [{"k": "ac", "n": 1}],
    "protection-from-energy": [{"k": "defense", "dt": "fire", "imm": False}],
    "stoneskin": [{"k": "defense", "dt": t, "imm": False} for t in ("bludg", "pierce", "slash")],
    "protection-from-poison": [{"k": "defense", "dt": "poison", "imm": False}, {"k": "condcure", "cond": "poisoned"}],
    "heroes-feast": [{"k": "defense", "dt": "poison", "imm": True}, {"k": "condimm", "cond": "frightened"},
                     {"k": "condimm", "cond": "poisoned"}],
}
BASE_MAXHP = T.MAXHP_SPELLS
_base_hints = None          # подсказки справочных заклинаний (spell_effects), задаются в install


def hp_word(n, temp=False):
    """«1 хит», «3 хита», «5 хитов» (и «временных»)."""
    n10, n100 = abs(n) % 10, abs(n) % 100
    w = "хит" if n10 == 1 and n100 != 11 else "хита" if 2 <= n10 <= 4 and not 12 <= n100 <= 14 else "хитов"
    if temp:
        w = ("временный " if w == "хит" else "временных ") + w
    return f"{n} {w}"


def signed(n):
    return f"{n:+d}".replace("-", "−")


def _int(v, lo, hi, dflt):
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except (TypeError, ValueError):
        return dflt


def clean_rules(form):
    """Правила из формы окна создания: поля rules-<n>-k, rules-<n>-n, rules-<n>-only… → [{k, …}]."""
    idx = sorted({int(m.group(1)) for key in form.keys() for m in [re.fullmatch(r"rules-(\d{1,3})-k", key)] if m})
    out = []
    for i in idx:
        def g(field):
            return str(form.get(f"rules-{i}-{field}") or "").strip()
        k, r = g("k"), {}
        if k == "ac":
            r["n"] = _int(g("n"), -10, 10, 2)
            if not r["n"]:
                continue
        elif k == "die":
            r = {"die": g("die") if g("die") in DICE else "к4", "scope": g("scope") if g("scope") in SCOPES else "atk-save",
                 "neg": g("sign") == "-"}
        elif k == "defense":
            if g("dt") not in CR.DTYPE_RU:
                continue
            r = {"dt": g("dt"), "imm": g("mode") == "imm"}
        elif k in ("condimm", "condcure", "pool"):
            cond = g("cond") or ("unconscious" if k == "pool" else "")
            if cond not in D.CONDITIONS_BY_ID:
                continue
            r["cond"] = cond
        elif k == "threshold":
            r = {"n": _int(g("n"), 1, 5000, 100), "then": g("then") if g("then") in D.CONDITIONS_BY_ID else "kill"}
        elif k == "drain":
            r["part"] = "full" if g("part") == "full" else "half"
        elif k == "turn":
            r = {"mode": "heal" if g("mode") == "heal" else "temp", "n": _int(g("n"), 1, 100, 5)}
        elif k == "maxhp":
            r = {"n": _int(g("n"), -100, 100, 5), "up": _int(g("up"), 0, 50, 0)}
            if not r["n"] and not r["up"]:
                continue
        elif k not in ("dust", "noheal"):
            continue
        r["k"] = k
        if g("only") in TYPES:
            r["only"] = g("only")
        out.append(r)
    return out[:MAX_RULES]


def describe(r, page=False):
    """Что делает правило — строка подсказки («цель с 60 хитами или меньше умирает (только нежить)»)."""
    k = r["k"]
    if k == "ac":
        t = f"КД целей {signed(r['n'])}"
    elif k == "die":
        t = f"{'−' if r.get('neg') else '+'}{r['die']} {SCOPES[r['scope']]}" + (" тем, кто провалил спасбросок" if r.get("neg") else "")
    elif k == "defense":
        t = ("иммунитет к урону" if r.get("imm") else "сопротивление урону") + f" ({CR.DTYPE_RU[r['dt']]})"
    elif k == "condimm":
        t = f"иммунитет к состоянию «{cname(r['cond'])}»"
    elif k == "condcure":
        t = f"снимает «{cname(r['cond'])}»"
    elif k == "threshold":
        t = f"цель с {r['n']} хитами или меньше " + ("умирает" if r["then"] == "kill" else f"получает состояние «{cname(r['then'])}»")
    elif k == "pool":
        t = (("выпавшее на костях — запас хитов" if page else "впишите в «Сколько» выпавшее на костях — это запас хитов") +
             f": состояние «{cname(r['cond'])}» ложится на целей "
             "по возрастанию хитов, пока хватает запаса")
    elif k == "drain":
        t = "вы восстанавливаете " + ("половину нанесённого урона" if r["part"] == "half" else "столько хитов, сколько нанесли урона")
    elif k == "turn":
        t = (f"в начале каждого хода цели — {hp_word(r['n'], True)}" if r["mode"] == "temp"
             else f"в начале каждого хода цель восстанавливает {hp_word(r['n'])}")
    elif k == "maxhp":
        t = f"максимум и текущие хиты целей {signed(r['n'])}" + (f" (ещё +{r['up']} за каждый круг ячейки выше)" if r.get("up") else "")
    elif k == "dust":
        t = "цель, у которой после урона 0 хитов, обращается в прах"
    else:
        t = "цель, получившая урон, не может восстанавливать хиты до начала вашего следующего хода"
    return t + (f" (только {TYPES[r['only']]})" if r.get("only") else "")


def hint(sp, nums, page=False):
    """Подсказка окна «Действие» для своего заклинания с правилами или вторым видом урона — или None.
    page — та же строка для страницы заклинания (без слов про окно)."""
    rules, part = sp.get("rules") or [], sp.get("part2") or {}
    if not rules and not part:
        return None
    bits = [describe(r, page) for r in rules]
    boom = SN.burst_of(sp["id"]) if sp.get("id") and part else None          # на основе «Ледяного кинжала»: второй урон — взрыв, у него свой шаг
    if boom:
        bits.append(f"взрыв {part['dmg']} {CR.DTYPE_IN[part['dt']]} по спасброску — цели и всем в {boom['ft']} футах, и при промахе")
    elif part:
        bits.append(f"ещё {part['dmg']} {CR.DTYPE_IN[part['dt']]}" + ("" if page else " — вторая строка урона уже добавлена"))
    if any(r["k"] in LASTING for r in rules):
        dur = (sp.get("duration") or "").lower()
        if "мгновен" in dur and not sp.get("concentration"):
            bits.append("срок — минута боя (заклинание мгновенное)")         # как в span: 10 раундов
        else:
            bits.append(f"срок — {dur or 'пока не рассеется'}" + (", пока вы концентрируетесь" if sp.get("concentration") and "концентрац" not in dur else ""))
    nums = nums or {}
    pool = any(r["k"] == "pool" for r in rules)
    effect = "none" if pool else "damage" if nums.get("dmg") else "heal" if nums.get("heal") else "none"
    out = {"effect": effect, "text": "; ".join(bits) + ".", "restore": None, "energy": False, "amount": None}
    if part and not boom:
        out["part"] = {"dt": CR.DTYPE_RU[part["dt"]], "dice": part["dmg"]}
    return out


def publish(a, spells, nums):
    """После sync своих заклинаний: подсказки окна «Действие» и метки максимума хитов — с новыми правилами."""
    if a is None or _base_hints is None:
        return
    hints = dict(_base_hints)
    for s in spells:
        h = hint(s, nums.get(s["id"]))
        if h:
            hints[s["id"]] = h
    a.spell_hints = hints
    T.MAXHP_SPELLS = BASE_MAXHP + tuple(f"{s['id']}:maxhp" for s in spells)


def span(sp, wt, actor):
    """Срок меток заклинания по его длительности: rounds, или mins и ends (часы мира), и conc при концентрации."""
    kw, text = {}, (sp.get("duration") or "").lower()
    m = re.search(r"(\d+)\s*(раунд|минут|час|д(?:ень|ня|ней)|сут)", text)
    rounds = minutes = None
    if m:
        n, u = int(m.group(1)), m.group(2)
        if u.startswith("раунд"):
            rounds = n
        else:
            minutes = n * (1 if u.startswith("минут") else 60 if u.startswith("час") else 1440)
    elif "мгновен" in text and not sp.get("concentration"):
        rounds = 10                     # у мгновенного эффект правила держится минуту боя
    if minutes is not None:
        if minutes <= 1:
            rounds = 10 * minutes
        elif wt is not None:
            kw.update(mins=minutes, ends=wt + minutes)
        else:
            rounds = min(99999, minutes * 10)
    if rounds:
        kw["rounds"] = rounds
    if sp.get("concentration"):
        kw["conc"] = {"src": actor, "spell": sp["name"]}
    return kw


def install(a):
    global _base_hints
    get_db = a.get_db
    _base_hints = dict(a.spell_hints)

    def world_time(cid):
        return get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def monster_of(tkey):
        kind, _, ref = tkey.partition(":")
        if kind != "en" or not ref.isdigit():
            return None
        row = get_db().execute("SELECT monster FROM combatants WHERE id = ?", (int(ref),)).fetchone()
        return a.bestiary.get(row["monster"], get_db()) if row and row["monster"] else None

    def kind_of(tkey):
        """Тип существа цели: у врага — из бестиария, герои и НПС — гуманоиды."""
        if tkey.startswith(("pc:", "npc:")):
            return "humanoid"
        return (monster_of(tkey) or {}).get("type_key", "")

    def fits(r, tkey):
        return not r.get("only") or kind_of(tkey) == r["only"]

    def rule(c, k):
        return next((r for r in c["rules"] if r["k"] == k), None)

    def rules_of(sid):
        sp = D.SPELLS_BY_ID.get(sid or "") or {}
        return (sp.get("rules") or []) if sp.get("own") else []

    def context(cid, sid, actor, a_pub, a_cb, lvl, f, opts):
        sp = D.SPELLS_BY_ID[sid]
        wt = world_time(cid)
        return {"sp": sid, "own": True, "name": sp["name"], "f": f or {}, "cid": cid, "opts": opts or {}, "actor": actor,
                "a_pub": a_pub, "a_cb": a_cb, "lvl": max(1, lvl or 1), "base_lvl": sp["level"], "wt": wt,
                "rules": rules_of(sid), "span": span(sp, wt, actor), "amount": 0, "picked": {}, "drain_full": 0,
                "drain_half": 0, "drain": 0, "self_dmg": 0, "healed": 0, "dc": 10, "heal_max": None}

    def cond_rounds(c):
        """Срок состояния от правила: раунды заклинания (до 10 минут), иначе — пока не снимут."""
        s = c["span"]
        return s.get("rounds") or (s["mins"] * 10 if s.get("mins") and s["mins"] <= 10 else None)

    def ac_rounds(c):
        s = c["span"]
        return s.get("rounds") or (min(99999, s["mins"] * 10) if s.get("mins") else 10 if s.get("conc") else 0)

    def hp_for_threshold(st, ctx):
        return int(st["form"].get("hp") or 0) if st.get("form") else T.current_hp(st, ctx)

    def raise_max(st, ctx, sp, text, add, notes, pub, name, **kw):
        """Прибавка (или убыль) максимума хитов: с собой не складывается — действует сильнейшая."""
        old = (T.spell_mark(st, sp) or {}).get("add") or 0
        if (add > 0 and add <= old) or (add < 0 and add >= old):
            notes.append(f"{pub}: «{name}» уже действует так же или сильнее ({signed(old)}).")
            return
        cur = T.current_hp(st, ctx)
        put_mark(st, sp, text, add=add, **kw)
        delta = add - old
        if delta > 0 and st["hp"] is not None:
            st["hp"] = (cur or 0) + delta
            if cur == 0:
                T.wake(st, ctx, notes)
        notes.append(f"{pub}: «{name}» — максимум хитов {signed(add)} → хиты {T.hp_str(st, ctx)}.")

    # ------------------------------------------------------------------ окно «Действие»
    def pool_pick(c, r, keys, snap):
        """«Запас хитов»: запас (выпавшее в «Сколько») тратится на целей по возрастанию текущих хитов."""
        pool, rows = c["amount"], []
        for tkey in keys:
            subj = a.subject_by_key(tkey, c["cid"], snap)
            if not subj:
                continue
            st, ctx = subj[0], subj[1]
            hp = T.current_hp(st, ctx)
            why = ""
            if not fits(r, tkey):
                why = f"действует только на {TYPES[r['only']]}"
            elif hp is None:
                why = "хиты цели неизвестны — решите сами"
            elif hp == 0 or has_cond(st, "unconscious"):
                why = "уже без сознания"
            elif has_cond(st, r["cond"]):
                why = f"уже «{cname(r['cond'])}»"
            rows.append((hp if hp is not None else 10**6, tkey, why))
        for hp, tkey, why in sorted(rows):
            if why:
                c["picked"][tkey] = why
            elif hp <= pool:
                pool -= hp
                c["picked"][tkey] = True
            else:
                c["picked"][tkey] = f"запаса не хватило (осталось {pool}, у цели {hp} хитов)"
        if not c["amount"]:
            c["picked"] = {k: "впишите в «Сколько», сколько выпало на костях" for k in c["picked"]}

    def apply(c, tkey, st, ctx, pub, effect, amount, saved, notes):
        """Правила на одну цель после урона или лечения (или вместо них)."""
        name, sid, lasting = c["name"], c["sp"], dict(c["span"])
        done, res, imm, ci = [], [], [], []
        for r in c["rules"]:
            k = r["k"]
            if not fits(r, tkey):
                continue
            harmful = (k == "ac" and r["n"] < 0) or (k == "die" and r.get("neg")) or (k == "maxhp" and r["n"] < 0)
            if harmful and saved:
                continue
            if k == "ac":
                ac_effects.add(st, "custom", value=r["n"], label=f"{name} ({signed(r['n'])} КД)", rounds=ac_rounds(c), source=c["actor"])
                done.append(f"КД {signed(r['n'])}")
            elif k == "die":
                text = f"{name} ({'−' if r.get('neg') else '+'}{r['die']})"
                M.add(st, "die", text, die=r["die"], scope=r["scope"], neg=1 if r.get("neg") else None, src=c["actor"],
                      src_name=c["a_pub"], **lasting)
                done.append(f"«{text}»")
            elif k == "defense":
                (imm if r.get("imm") else res).append(r["dt"])
            elif k == "condimm":
                ci.append(r["cond"])
            elif k == "condcure" and has_cond(st, r["cond"]):
                T._remove_condition(st, r["cond"])
                done.append(f"снято «{cname(r['cond'])}»")
            elif k == "turn":
                each = hp_word(r["n"], True) if r["mode"] == "temp" else "+" + hp_word(r["n"])
                put_mark(st, f"{sid}:{r['mode']}", f"{name}: {each} в начале хода", add=r["n"], **lasting)
                if r["mode"] == "temp" and r["n"] > st["temp"] and not ctx.dead:
                    st["temp"] = r["n"]
                    done.append(f"{each} сейчас и в начале каждого хода")
                else:
                    done.append(f"{each} в начале каждого хода")
            elif k == "maxhp":
                add = r["n"] + (r.get("up") or 0) * max(0, c["lvl"] - c["base_lvl"])
                if add:
                    raise_max(st, ctx, f"{sid}:maxhp", f"{name}: максимум хитов {signed(add)}", add, notes, pub, name, **lasting)
            elif k == "dust" and effect == "damage" and amount and T.current_hp(st, ctx) == 0 and not st.get("dust"):
                T.kill(st, ctx, f"«{name}» — от цели осталась кучка праха." +
                       (" Поднять может только «Истинное воскрешение» или «Исполнение желаний»." if ctx.is_pc else ""), notes, dust=True)
            elif k == "noheal" and effect == "damage" and amount:
                put_mark(st, f"{sid}:noheal", f"{name}: не может восстанавливать хиты",
                         **({"until": {"who": f"cb:{c['a_cb']}", "when": "start", "skip": 0}} if c["a_cb"] else {"rounds": 1}))
                done.append(f"не может восстанавливать хиты до начала следующего хода заклинателя ({c['a_pub']})")
            elif k == "drain" and effect == "damage" and amount:
                c["drain_full" if r["part"] == "full" else "drain_half"] += amount
        if res:
            put_mark(st, f"{sid}:res", f"{name}: сопротивление — " + ", ".join(CR.DTYPE_RU[t] for t in res), dt="+".join(res), **lasting)
            done.append("сопротивление: " + ", ".join(CR.DTYPE_RU[t] for t in res))
        if imm:
            put_mark(st, f"{sid}:imm", f"{name}: иммунитет — " + ", ".join(CR.DTYPE_RU[t] for t in imm), dt="+".join(imm), imm=1, **lasting)
            done.append("иммунитет к урону: " + ", ".join(CR.DTYPE_RU[t] for t in imm))
        if ci:
            put_mark(st, f"{sid}:ci", f"{name}: иммунитет к состояниям — " + ", ".join(cname(x) for x in ci), ci=",".join(ci), **lasting)
            done.append("иммунитет к состояниям: " + ", ".join(cname(x) for x in ci))
            for x in ci:
                if has_cond(st, x):
                    T._remove_condition(st, x)
                    done.append(f"снято «{cname(x)}»")
        if done:
            notes.append(f"{pub}: «{name}» — " + "; ".join(done) + ".")

    def threshold(c, th, tkey, st, ctx, pub, notes):
        """«Порог хитов»: True — сработало (смерть или состояние), урона тогда нет."""
        hp = hp_for_threshold(st, ctx)
        if hp is None:
            notes.append(f"{pub}: хиты цели неизвестны — решите сами, сработал ли «{c['name']}» (порог {th['n']}).")
            return False
        if hp > th["n"]:
            notes.append(f"{pub}: {hp} хитов — больше {th['n']}, порог «{c['name']}» не сработал.")
            return False
        if th["then"] == "kill":
            T.kill(st, ctx, f"«{c['name']}» — {hp} хитов, не больше {th['n']}: смерть.", notes)
        else:
            T.add_condition(st, ctx, th["then"], cond_rounds(c), None, notes)
        return True

    prev_cast, prev_instead, prev_after, prev_finish = a.spell_cast, a.spell_instead, a.spell_after, a.spell_finish

    def spell_cast(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap):
        c = prev_cast(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot, src_spell, target_keys, names, snap)
        if not rules_of(src_spell):
            return c
        sp = D.SPELLS_BY_ID[src_spell]
        lvl = int(slot) if str(slot).isdigit() else (opts["pact"]["level"] if slot == "pact" and opts.get("pact") else sp["level"])
        own = context(cid, src_spell, actor_key, a_pub, a_cb, lvl, f, opts)
        own["heal_max"] = (c or {}).get("heal_max")          # «Маяк надежды» (spell_effects.adjust) — и для своих лечилок
        own["amount"] = _int(f.get("amount"), 0, 10**6, 0)
        pool = rule(own, "pool")
        if pool:
            pool_pick(own, pool, [k for k in target_keys if k in names], snap)
        return own

    def spell_instead(c, tkey, st, ctx, pub, t_cb, notes, amount):
        if not (c and c.get("own")):
            return prev_instead(c, tkey, st, ctx, pub, t_cb, notes, amount)
        saved = bool(c["f"].get(f"half_{tkey}"))
        pool = rule(c, "pool")
        if pool:
            pick = c["picked"].get(tkey)
            if pick is True:
                T.add_condition(st, ctx, pool["cond"], cond_rounds(c), None, notes)
            elif pick:
                notes.append(f"{pub}: «{c['name']}» не действует — {pick}.")
            apply(c, tkey, st, ctx, pub, "none", 0, saved, notes)
            return True
        th = rule(c, "threshold")
        if th and fits(th, tkey) and not saved and threshold(c, th, tkey, st, ctx, pub, notes):
            apply(c, tkey, st, ctx, pub, "none", 0, saved, notes)
            return True
        return False

    def spell_after(c, tkey, st, ctx, pub, effect, amount, half, notes):
        if not (c and c.get("own")):
            return prev_after(c, tkey, st, ctx, pub, effect, amount, half, notes)
        apply(c, tkey, st, ctx, pub, effect, amount, bool(half), notes)

    def spell_finish(c, a_st, a_ctx, a_save, a_gm, a_cb, cb, pub_notes, gm_notes):
        if not (c and c.get("own")):
            return prev_finish(c, a_st, a_ctx, a_save, a_gm, a_cb, cb, pub_notes, gm_notes)
        hp = c["drain_full"] + c["drain_half"] // 2
        if hp:
            notes = gm_notes if a_gm else pub_notes
            notes.append(f"{c['a_pub']}: «{c['name']}» — вампиризм, восстанавливает {hp_word(hp)}.")
            T.apply(a_st, a_ctx, a._OpForm(op="heal", n=hp), notes)
            a_save()

    a.spell_cast, a.spell_instead, a.spell_after, a.spell_finish = spell_cast, spell_instead, spell_after, spell_finish

    # ------------------------------------------------------------------ групповой спасбросок
    prev_on_save = a.spell_on_save

    def spell_on_save(gs, cid, key, ok, st, ctx, pub, notes, amount):
        if not rules_of(gs.get("sp")):
            return prev_on_save(gs, cid, key, ok, st, ctx, pub, notes, amount)
        sp = D.SPELLS_BY_ID[gs["sp"]]
        c = context(cid, gs["sp"], gs.get("actor", ""), gs.get("actor_name", ""), None, sp["level"], {}, {})
        th = rule(c, "threshold")
        if th and fits(th, key) and not ok:
            threshold(c, th, key, st, ctx, pub, notes)
        apply(c, key, st, ctx, pub, "damage" if amount else "none", amount, bool(ok), notes)
        if c["drain_full"] or c["drain_half"]:                  # вампиризм копится по целям, лечение — в spell_saves_done
            d = gs.setdefault("_drain", {"full": 0, "half": 0})
            d["full"] += c["drain_full"]
            d["half"] += c["drain_half"]

    prev_done = getattr(a, "spell_saves_done", None)

    def spell_saves_done(gs, cid, snap, pub, gm):
        """После «Применить»: вампиризм — заклинатель лечится один раз на сумму со всех целей, как в окне «Действие»."""
        if prev_done:
            prev_done(gs, cid, snap, pub, gm)
        d = gs.pop("_drain", None)
        hp = (d["full"] + d["half"] // 2) if d else 0
        if not hp:
            return
        name = D.SPELLS_BY_ID[gs["sp"]]["name"]
        subj = a.subject_by_key(gs.get("actor") or "", cid, snap)       # свежее состояние: заклинатель мог быть и целью
        if not subj:
            gm.append(f"{gs.get('actor_name') or 'Заклинатель'}: «{name}» — вампиризм: впишите лечение, {hp_word(hp)}.")
            return
        st, ctx, save, is_gm, a_pub = subj[:5]
        notes = gm if is_gm else pub
        notes.append(f"{a_pub}: «{name}» — вампиризм, восстанавливает {hp_word(hp)}.")
        T.apply(st, ctx, a._OpForm(op="heal", n=hp), notes)
        save()

    a.spell_on_save, a.spell_saves_done = spell_on_save, spell_saves_done

    # ------------------------------------------------------------------ начало хода: «Каждый ход»
    prev_fire = a.fire_turn_event
    turn_sp = re.compile(re.escape(PREFIX) + r"\d+:(temp|heal)")

    def fire_turn_event(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
        prev_fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)
        if when != "start":
            return
        row = who_row
        if row["kind"] == "enemy":          # состояние врага — в строке боя: прежний шаг мог его уже записать
            row = get_db().execute("SELECT * FROM combatants WHERE id = ?", (who_row["id"],)).fetchone() or who_row
        subj = a.combatant_subject(row, chars, npc_names, snap)
        if not subj:
            return
        st, ctx, save, gm = subj
        mine = [m for m in st.get("marks") or [] if m["k"] == "spell" and turn_sp.fullmatch(m.get("sp") or "")]
        if not mine or ctx.dead or (ctx.is_pc and st["death"]["f"] >= 3):
            return
        cb = get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (who_row["combat_id"],)).fetchone()
        live = {m["id"] for m in a.live_marks(st, cb["campaign_id"])} if cb else {m["id"] for m in mine}
        notes, changed = (gm_notes if gm else pc_notes), False
        for m in mine:
            if m["id"] not in live:
                continue
            n, label = m.get("add") or 0, (m.get("t") or "").split(":")[0]
            if m["sp"].endswith(":temp"):
                if n > st["temp"]:
                    st["temp"] = n
                    notes.append(f"{ctx.name}: «{label}» — {hp_word(n, True)}.")
                    changed = True
            else:
                cur, mx = T.current_hp(st, ctx), T.max_hp(st, ctx)
                if cur is not None and mx and cur < mx and not T.heal_block(st):
                    T.heal(st, ctx, n, notes)
                    notes.append(f"{ctx.name}: «{label}» — +{n} → {T.hp_str(st, ctx)}.")
                    changed = True
        if changed:
            save()

    a.fire_turn_event = fire_turn_event

    # ------------------------------------------------------------------ «не может лечиться» от своего заклинания
    base_block = T.heal_block

    def heal_block(st):
        name = base_block(st)
        if name:
            return name
        m = next((x for x in st.get("marks") or [] if x["k"] == "spell" and (x.get("sp") or "").startswith(PREFIX)
                  and x["sp"].endswith(":noheal")), None)
        return (m.get("t") or "").split(":")[0] if m else ""

    T.heal_block = heal_block
