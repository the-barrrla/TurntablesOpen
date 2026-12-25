"""Прибавки подкласса к заклинаниям (fx.spell_add): окно «Действие» само прибавляет их к урону или лечению.

Запись: {"key", "name", "n": число, "per": столько же за каждый круг ячейки, "dice": кости (hd — своя Кость Хитов), "dt": вид урона
(нет — как у заклинания)}. Кому подходит: to — damage (по умолчанию) или heal; cantrip — только заговоры, lv — с этого круга;
save, atk — только со спасброском или с броском атаки; dts — виды урона (подходит и второй вид: «Небесный огонь»); schools — школы; en — список заклинаний, sets — выбранные в этих наборах; cls — заклинания
этого класса: выученные им, из его списка и те, что дали его умения; always — всегда подготовленные
от подкласса (False — все остальные); vs — виды существ
(только подсказка); need — метка или ярость (combat_rules._need_ok). hit и dc — к броску атаки и Сл этих заклинаний.
opt — не само, а отметкой в окне: res, n_res — трата; turn — раз в ход; up — заклинание действует на столько кругов выше;
pre — отметка стоит сразу, снимают её, когда условие не выполнено; tip — это условие словами.
one — прибавка не на весь урон: roll — одному броску (у «Палящего луча» — одному лучу; урон, который бросают раз на всех,
растёт у всех), target — одному броску и одной цели. У заклинания с концентрацией такая прибавка — один раз за накладывание.

Подключение: install(app_module) из turntables/subclass_triggers.py; список заклинаний окна — app.action (adds), числа Сл и
атаки — turntables/hero_gifts.py, отметки — templates/action.html и static/action-form.js, трата — app.action (apply).
"""
import json

from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import metamagic
from turntables import multiclass as MC
from turntables import spell_numbers_data as ND

A = None          # модуль app (install)
KEYS = ("name", "n", "per", "dice", "dt", "to", "opt", "up", "pre", "one")
HEALS = {"heal", "mass-heal", "life-transference"}          # лечат, а костей лечения в числах нет: 70, доля из 700, вдвое от урона себе


def given(calc, cid):
    """Заклинания не из списка класса cid, которые герою дали умения этого класса: «Начинающий маг» домена магии — два
    заговора волшебника, и для жреца они — заклинания жреца. → {id}."""
    p = MC.part(calc, cid)
    if not p:
        return set()
    got, out, sets = p.get("chosen") or {}, set(), set()
    todo = [f[3] or {} for f in CD.features_up_to(cid, (p.get("subclass") or {}).get("id"), p["level"])]
    while todo:
        meta = todo.pop()
        for one in [meta] + CO._fx_list(meta.get("fx")):
            out |= {sp["id"] for sp in map(D.spell_by_en, one["cantrips"] if isinstance(one.get("cantrips"), list) else ()) if sp}
            for key in {x["set"] for x in one.get("picks") or ()} - sets:
                sets.add(key)
                spec = CO.OPTIONS.get(key) or {}
                if spec.get("type") == "spell":
                    out |= set(got.get(key) or ())
                elif spec.get("type") == "opt":
                    todo += [spec["by_id"][x] for x in got.get(key) or () if x in spec["by_id"]]
    return out


def of_class(calc, cid, sp, more):
    """Заклинание класса cid: выученное им или данное его подклассом; о неизвестном герою судим по списку класса. У мультикласса
    важно, от какого класса оно выучено: «Огненный шар» чародея — не заклинание волшебника."""
    if sp["id"] in more:
        return True
    own = next((s for s in calc.get("spells") or () if s["id"] == sp["id"]), None) or {}
    if calc.get("classes"):
        if own.get("by"):
            return cid in own["by"]
    elif own and own.get("mode") != "granted" and (calc.get("cls") or {}).get("id") == cid:
        return True
    return cid in sp.get("classes", ())


def kinds(r):
    """Виды урона прибавки: {"fire", …} — в данных они словами («огонь»)."""
    return {CR.dtype_id(x) or x for x in r.get("dts") or ()}


def rows(calc):
    got = (calc or {}).get("chosen") or {}
    fx = (calc or {}).get("fx") or {}
    out = [dict(r, ids={i for x in r["sets"] for i in got.get(x) or ()}) if r.get("sets") else r for r in fx.get("spell_add") or []]
    out = [dict(r, given=given(calc, r["cls"]), calc=calc) if r.get("cls") else r for r in out]
    mine = {str(n).lower() for names in (fx.get("always") or {}).values() for n in names} if any("always" in r for r in out) else ()
    return [dict(r, mine=mine) if "always" in r else r for r in out]


def fits(r, sp, n, dts=None):
    """Подходит ли прибавка заклинанию sp с числами n (turntables/spell_numbers.py). dts — виды, которыми оно бьёт на самом
    деле («Цветной шарик», «Преобразованное»); None — как в числах, "any" — вид не важен."""
    n, lv = n or {}, sp["level"]
    if r.get("cantrip") and lv or lv < r.get("lv", 0) or r.get("en") and sp.get("en") not in r["en"] or r.get("schools") and sp.get("school") not in r["schools"]:
        return False
    if "given" in r and not of_class(r["calc"], r["cls"], sp, r["given"]):
        return False
    if "ids" in r and sp["id"] not in r["ids"] or "mine" in r and (str(sp.get("en") or "").lower() in r["mine"]) != bool(r["always"]):
        return False
    if r.get("save") and not n.get("save") or r.get("atk") and not n.get("atk"):
        return False
    if r.get("dts") and dts != "any" and not kinds(r) & (set(dts) if dts is not None else {n.get("dt")} | {x[1] for x in n.get("parts") or ()}):
        return False
    if r.get("up"):
        return bool(lv and n.get("up"))
    if r.get("hit") or r.get("dc"):
        return True
    return bool(n.get("heal") or sp["id"] in HEALS if r.get("to") == "heal" else n.get("dmg") or n.get("ask"))


def held(st, sp):
    """Это заклинание держат концентрацией прямо сейчас."""
    return bool(sp) and str(((st or {}).get("conc") or {}).get("spell") or "").lower() == sp["name"].lower()


def held_level(st, sp):
    """Каким кругом держат это заклинание: повтор на следующих ходах идёт без ячейки, а урон и лечение — по ней. 0 — не держат или круг неизвестен."""
    return (st["conc"].get("lvl") or 0) if held(st, sp) and sp["id"] not in ND.FIRST_ONLY else 0


def fired(st, sp):
    """Подготовленное заклинание, которое сработало и ещё не записано: метка {"id", "lv" — круг потраченной ячейки} или None."""
    return next((m for m in (st or {}).get("marks") or [] if sp and m["k"] == "fired" and m.get("sid") == sp["id"]), None)


def paid_level(st, sp):
    """Круг уже оплаченного заклинания: подготовленного или того, что держат концентрацией. 0 — платить ещё нечем не платили."""
    m = fired(st, sp)
    return m.get("lv") or 0 if m else held_level(st, sp)


def spent(st, sp):
    """Прибавка «одному броску» этого заклинания уже ушла: оно держится концентрацией, и урон или лечение им уже были."""
    return held(st, sp) and bool(st["conc"].get("one"))


def of_spell(calc, sp, n, st=None):
    """Прибавки к этому заклинанию для окна: [{"k", "name", "n", …}] — числа без условий и отметки. dts — каким видам урона:
    подходит ли нынешний, решает окно (вид урона выбирают у «Цветного шарика» и меняют «Преобразованным заклинанием»)."""
    loose = not (n or {}).get("dt") or "transmuted" in metamagic.known(calc or {})
    ctx = {"marks": (st or {}).get("marks") or [], "toggles": (st or {}).get("toggles") or {}}
    out = []
    for r in rows(calc):
        if fits(r, sp, n, "any" if loose else None) and CR._need_ok(r.get("need"), ctx) and any(r.get(k) for k in ("n", "per", "dice", "up")) and not (r.get("one") and spent(st, sp)):
            one = {"k": r["key"], **{k: r[k] for k in KEYS if r.get(k)}}
            if r.get("dts"):
                one["dts"] = sorted(kinds(r))
            if one.get("dice") == "hd":
                one["dice"] = f"1к{A.hit_dice_info({'calc': calc}, st)[0] if st else 8}"
            if r.get("dt") == "mark":          # стихия выбрана вместе с обликом
                one["dt"] = CR._mark_tail(r["need"].partition(":")[2], ctx)
            elif r.get("dt"):
                one["dt"] = CR.dtype_id(r["dt"]) or r["dt"]
            out.append(one)
    return out


def plain(r, n):
    """Само ложится на основной урон: без отметки, вид тот же — для подписи «Урон» до броска."""
    return not r.get("opt") and not r.get("dt") and r.get("to") != "heal" and (not r.get("dts") or (n or {}).get("dt") in r["dts"])


def flat(calc, sp, n, st, lvl, on=()):
    """Сколько хитов прибавят к лечению умения: числом и максимумом костей; on — ключи отметок окна."""
    got = [r for r in of_spell(calc, sp, n, st) if r.get("to") == "heal" and not r.get("up") and (not r.get("opt") or r["k"] in on)]
    return sum((r.get("n") or 0) + (r.get("per") or 0) * lvl + CR.dice_max(r.get("dice") or "") for r in got), [r["name"] for r in got]


def one_target(calc, sp, n, st, f, lvl, parts):
    """Прибавка к урону одной из нескольких целей («Сияющая душа»): кому — поле one_to окна. → (ключ цели, [{"n", "dt", "name"}])."""
    key = f.get("one_to") or ""
    if not key or key not in f.getlist("target") or len(set(f.getlist("target"))) < 2:
        return "", []
    out, on = [], f.getlist("spadd")
    for r in of_spell(calc, sp, n, st):
        if r.get("one") != "target" or r.get("to") == "heal" or r.get("opt") and r["k"] not in on:
            continue
        dt = next((d for p in parts for d in p["dts"] or [""] if not r.get("dts") or d in r["dts"]), None)
        num = (r.get("n") or 0) + (r.get("per") or 0) * lvl
        if dt is not None and num > 0:
            out.append({"n": num, "dt": dt, "name": r["name"]})
    return (key, out) if out else ("", [])


def grown(parts, more):
    """Части урона с прибавкой одной цели: она входит в тот же бросок — к части своего вида."""
    out = [dict(p) for p in parts]
    for x in more or ():
        p = next((p for p in out if p.get("dt") == x["dt"]), None) or next((p for p in out if x["dt"] in (p.get("dts") or ())), None)
        if p:
            p["n"] += x["n"]
        else:
            out.append({"n": x["n"], "dt": x["dt"], "dts": [x["dt"]], "ru": CR.DTYPE_RU.get(x["dt"], "")})
    return out


def tweak(old, key, more):
    """Та же прибавка в просьбе о спасброске: строка одной цели (turntables/group_saves.py)."""
    if key:
        old = dict(old or {})
        old[key] = dict(old.get(key) or {}, more=more)
    return old


def used(calc, sp, n, st, f):
    """Заклинание с концентрацией нанесло урон или вылечило: прибавка «одному броску» ушла до следующего накладывания."""
    c, on = st.get("conc") or {}, f.getlist("spadd")
    if (c.get("spell") or "").lower() != sp["name"].lower() or f.get("effect") not in ("damage", "heal"):
        return False
    if not any(CR.to_int(v, 0) for k in f if k == "amount" or k == "part_n" or k.startswith("amt_") for v in f.getlist(k)):
        return False
    dts = {d for t in [f.get("dtype")] + f.getlist("part_dt") for d in CR.types_all(t or "")}
    if any(r.get("one") and (r.get("to") == "heal") == (f.get("effect") == "heal") and (not r.get("opt") or r["k"] in on)
           and (not r.get("dts") or dts & set(r["dts"])) for r in of_spell(calc, sp, n, st)):
        c["one"] = 1
        return True
    return False


def nums(calc, sp, base, st=None):
    """Сл и атака заклинания с прибавкой умения («Учёный по заговорам»): base — {"ability", "dc", "attack"}. → новые числа или None."""
    ctx = {"marks": (st or {}).get("marks") or [], "toggles": (st or {}).get("toggles") or {}}
    on = [r for r in rows(calc) if (r.get("hit") or r.get("dc")) and not r.get("opt") and fits(r, sp, {}) and CR._need_ok(r.get("need"), ctx)]          # «Форма представителя магии» — только пока держится
    hit, dc = sum(int(r.get("hit") or 0) for r in on), sum(int(r.get("dc") or 0) for r in on)
    if not base or not (hit or dc):
        return None
    return dict(base, dc=(base.get("dc") or 0) + dc, attack=D.fmt_mod(CR.to_int(base.get("attack"), 0) + hit))


def ticks(cid, akey):
    """Отметки окна: [{"key", "name", "cost", "off": почему нельзя}]."""
    ch = A.get_character(int(akey[3:])) if akey.startswith("pc:") and akey[3:].isdigit() else None
    mine = [r for r in rows(ch["calc"]) if r.get("opt")] if ch else []
    if not mine:
        return []
    st, (cb, row) = A.load_char_state(ch["id"]), A.combat_row_of(cid, akey)
    ctx, out = A.char_ctx(ch), []
    for r in mine:
        left, cost, off = None, [r["tip"]] if r.get("tip") else [], ""
        if r.get("res"):
            left = A.hd_left(ch["calc"], st) if A.is_hd(r["res"]) else next((x["cur"] for x in st["resources"] if x.get("key") == r["res"]),
                                                                            next((D.filled(p) for p in ctx.presets if p[0] == r["res"]), 0))
            cost.append(f"осталось {left}")
            off = "кончилось" if left < r.get("n_res", 1) else ""
        if r.get("turn"):
            cost.append("раз в ход")
            if cb and row and json.loads(row["econ"] or "{}").get("sa:" + r["key"]) == A.combat_turn_key(cb):
                off = "уже было в этот ход"
        what = ("на круг" if r["up"] == 1 else f"на {r['up']} круга") + " выше ячейки" if r.get("up") else f"+{r['dice']}" if r.get("dice") and r["dice"] != "hd" else "+ Кость Хитов" if r.get("dice") else f"+{r.get('n') or r.get('per')}"
        out.append({"key": r["key"], "name": r["name"], "text": what, "cost": ", ".join(cost), "off": off, "pre": r.get("pre")})
    return out


def apply(cid, akey, opts, sp, f, st, ctx, save, notes):
    """Записано заклинание с отметками: списать траты. → названия для строки лога."""
    names, want = [], set(f.getlist("spadd"))
    dts = {d for t in [f.get("dtype")] + f.getlist("part_dt") for d in CR.types_all(t or "")}
    for r in rows(opts["ch"]["calc"]) if want else ():
        if r["key"] not in want or not r.get("opt") or not fits(r, sp, A.spell_numbers_cast(sp["id"]), dts if f.get("effect") == "damage" else None):
            continue
        if r.get("res"):
            spent, err = A.spend_resource(st, ctx, r["res"], r.get("n_res", 1))
            if err:
                notes.append(f"«{r['name']}» не засчитано. {err}")
                continue
            save()
            notes.append(f"{ctx.name}: {spent}.")
        if r.get("turn"):
            cb, row = A.combat_row_of(cid, akey)
            if row and cb:
                db = A.get_db()
                econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"] or "{}")
                econ["sa:" + r["key"]] = A.combat_turn_key(cb)
                db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        names.append(r["name"])
    return names


def install(a):
    global A
    A = a
    a.spell_adds = of_spell
    a.spell_adds_apply = apply
    a.spell_adds_used, a.spell_adds_grown, a.spell_adds_tweak = used, grown, tweak
    a.app.jinja_env.globals["spell_add_ticks"] = ticks
