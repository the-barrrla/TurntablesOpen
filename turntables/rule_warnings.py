"""Предупреждения по правилам в «⚡ Действии».

- Бонусным действием уже наложено заклинание — «В этот ход можно только заговор временем действия» (и в обратную сторону);
- дорогие компоненты: «Нужны алмазы за 300 зм — в инвентаре есть / нет»; расходуемый компонент списывается при записи;
  компонент-монеты («монеты на 2 зм, расходуемые заклинанием») сверяется с кошельком героя и списывается из него;
- тот же эффект уже действует на цели: «Благословение не складывается»;
- «Контрзаклинание» и «Рассеивание магии» против высокого круга: «Нужна проверка: Сл 10 + круг = 15»;
- доспех без владения: заклинания накладывать нельзя (в листе — серым с причиной).
Предупреждение никогда не запрещает: «Всё равно записать» — действие записывается с пометкой «на решение Мастеру».

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, request

from turntables.reference_texts import original

STEMS_SKIP = {"стоящ", "стоим", "общей", "котор", "кажды", "немно", "расхо", "минимум", "как", "заклин"}


def material_cost(text):
    """«бриллиантовая пыль, стоящая как минимум 100 зм, расходуемая заклинанием» → (100, True, ['брилл', 'пыль'])."""
    if not text or "зм" not in text:
        return None
    m = re.search(r"(\d[\d\s]*)\s*зм", text)
    cost = int(re.sub(r"\s", "", m.group(1))) if m else 0
    words = [w.lower() for w in re.findall(r"[А-Яа-яЁё]{4,}", text.split("зм")[0])]
    stems = [w[:5] for w in words if not any(w.startswith(s) for s in STEMS_SKIP)]
    return cost, "расход" in text.lower(), list(dict.fromkeys(stems))[:6]


COIN_CP = (("pp", 1000), ("gp", 100), ("ep", 50), ("sp", 10), ("cp", 1))
COIN_MATERIAL = re.compile(r"монет\w*\s+на\s+(\d+)\s*зм")
COIN_UP = re.compile(r"[Цц]ена материального компонента растёт на (\d+) зм за каждый уровень ячейки")


def coin_material(sp, slot_lvl):
    """Компонент «монеты на 2 зм, расходуемые заклинанием» → цена в зм с учётом ячейки; None — компонент не монеты.
    «Цена материального компонента растёт на 1 зм за каждый уровень ячейки выше первого» — из «На больших уровнях»."""
    m = COIN_MATERIAL.match(sp.get("material") or "")
    if not m:
        return None
    gp = int(m.group(1))
    up = COIN_UP.search(original(sp.get("higher") or ""))
    if up and slot_lvl > sp["level"]:
        gp += int(up.group(1)) * (slot_lvl - sp["level"])
    return gp


def pay_coins(coins, cp):
    """Списать cp медных монет из кошелька {"gp": 15, …}: новый кошелёк или None, если не хватает.
    Сначала монеты без размена от крупных к мелким, остаток — одной монетой покрупнее со сдачей (зм, см, мм)."""
    have = {k: max(0, int(coins.get(k, 0) or 0)) for k, _ in COIN_CP}
    if sum(have[k] * v for k, v in COIN_CP) < cp:
        return None
    rest = cp
    for k, v in COIN_CP:
        n = min(have[k], rest // v)
        have[k] -= n
        rest -= n * v
    if rest:
        k, v = min(((k, v) for k, v in COIN_CP if have[k] and v > rest), key=lambda kv: kv[1])
        have[k] -= 1
        change = v - rest
        for ck, cv in (("gp", 100), ("sp", 10), ("cp", 1)):
            have[ck] += change // cv
            change %= cv
    return {**coins, **have}


def unproficient_armor(items, calc):
    """Надетый доспех или щит, которым герой не владеет, — название или ''."""
    owned = (calc.get("proficiencies") or {}).get("owned", {})
    for i in items:
        d = i.get("data") or {}
        if not d.get("equipped") or i["kind"] not in ("armor", "shield"):
            continue
        cat = "shield" if i["kind"] == "shield" else d.get("armor_cat") or ""
        if cat and cat != "cloth" and f"armor:{cat}" not in owned:
            return i["name"]
    return ""


def install(a):
    app, get_db = a.app, a.get_db

    def check(cid, akey, f):
        """[{"text", "level": "warn" | "info", "code"}] для формы действия."""
        out = []
        kind = f.get("type", "")
        src = f.get("src_sel", "")
        cb0, row0 = a.combat_row_of(cid, akey)
        if row0 is not None and json.loads(row0["extra"] or "{}").get("rider") and f.get("econ", "action") in ("action", "bonus", "attack")                 and not (kind == "common" and f.get("common") in ("dash", "disengage", "dodge")):       # управляемый скакун (1.33)
            out.append({"code": "mount", "level": "warn", "text": "Управляемый скакун в свой ход может только Рывок, Отход или Уклонение."})
        weapon = src if kind == "attack" else f.get("dis_src", "") if kind == "common" and f.get("common") == "disarm" else ""
        lost = a.disarm_warn(cid, akey, weapon)      # оружие выбито и лежит на земле (turntables/disarm.py)
        if lost:
            out.append({"code": "dropped", "level": "warn", "text": lost})
        ban = a.reaction_ban(akey) if f.get("econ") == "reaction" else ""       # «Массивный урон» (turntables/wounds.py)
        if ban:
            out.append({"code": "no-reaction", "level": "warn", "text": f"Реакций сейчас нет: {ban}."})
        arm = a.injury_arm(cid, akey, weapon) if weapon else ""       # длительные травмы (turntables/injuries.py)
        if arm:
            out.append({"code": "one-arm", "level": "warn", "text": arm[0].upper() + arm[1:] + "."})
        need = a.injury_act(cid, akey) if f.get("econ", "action") in ("action", "attack") else None
        if need:
            out.append({"code": "injury", "level": "warn", "text": f"{need['name']}: перед действием спасбросок Телосложения Сл {need['dc']}."})
        if kind != "spell":
            return out
        sid = src.split("=", 1)[1] if src.startswith("src-spell=") else ""
        sp = a.dnd_data.SPELLS_BY_ID.get(sid)
        econ_slot = f.get("econ", "action")
        cb, row = a.combat_row_of(cid, akey)
        econ = json.loads(row["econ"] or "{}") if row else {}
        level = sp["level"] if sp else None
        if econ.get("bspell") and econ_slot == "action" and level:
            out.append({"code": "bonus-spell", "level": "warn", "text": "В этот ход уже наложено заклинание бонусным действием, поэтому действием можно наложить только заговор."})
        if econ.get("aspell") and econ_slot == "bonus":
            out.append({"code": "action-spell", "level": "warn", "text": "В этот ход действием уже наложено заклинание 1+ круга, поэтому бонусным действием заклинание наложить нельзя."})
        kind_a, _, ref = akey.partition(":")
        ch = a.get_character(int(ref)) if kind_a == "pc" and ref.isdigit() else None
        items = a.load_items(ch["id"]) if ch else []
        if ch:
            arm = unproficient_armor(items, ch["calc"])
            if arm:
                out.append({"code": "armor", "level": "warn", "text": f"«{arm}»: в доспехе без владения заклинания накладывать нельзя."})
        def slot_level():
            slot = f.get("slot", "")
            if slot.isdigit():
                return int(slot)
            pact = a.tracker_view(ch).get("pact") if slot == "pact" and ch else None
            return pact["level"] if pact else sp["level"]
        gp = coin_material(sp, slot_level()) if sp else None
        if gp and ch:                           # монеты — из кошелька героя, не из инвентаря
            purse = a.load_char_state(ch["id"]).get("coins") or {}
            if pay_coins(purse, gp * 100) is None:
                out.append({"code": "material", "level": "warn", "text": f"Нужно: монеты на {gp} зм. В кошельке столько нет ({a.coins_text(purse)})."})
            else:
                out.append({"code": "material-ok", "level": "info", "coins": gp,
                            "text": f"Нужно: монеты на {gp} зм. В кошельке {a.coins_text(purse)} (спишется при записи)."})
        elif sp and sp.get("material") and gp is None:
            mc = material_cost(sp["material"])
            if mc and mc[0]:
                cost, used, stems = mc
                have = [i for i in items if i["qty"] > 0 and any(s in i["name"].lower() for s in stems)]
                what = sp["material"].split(",")[0]
                if have:
                    out.append({"code": "material-ok", "level": "info", "item": have[0]["id"] if used else None,
                                "text": f"Нужно: {what} за {cost} зм. В инвентаре есть «{have[0]['name']}»" + (" (спишется при записи)" if used else "") + "."})
                elif ch:
                    out.append({"code": "material", "level": "warn", "text": f"Нужно: {what} за {cost} зм. В инвентаре такого нет."})
        if sp and sid in ("counterspell", "dispel-magic"):
            try:
                target_lvl = int(f.get("cs_level") or 0)
            except ValueError:
                target_lvl = 0
            slot_lvl = slot_level()
            if target_lvl > slot_lvl:
                out.append({"code": "high-level", "level": "info", "text": f"Нужна проверка заклинательной характеристики: Сл 10 + {target_lvl} = {10 + target_lvl}."})
        if sp:
            for tkey in f.getlist("target"):
                c = a.combat_creature(tkey, cid)
                if not c:
                    continue
                same = [m for m in a.live_marks(c["st"], cid) if (m.get("conc") or {}).get("spell", "").lower() == sp["name"].lower()]
                same += [e for e in c["st"].get("ac_effects") or [] if e.get("key") == sid]
                if same:
                    out.append({"code": "stack", "level": "warn", "text": f"«{sp['name']}» не складывается: на цели «{c['name']}» он уже действует."})
        return out

    a.rule_warnings = check

    @app.route("/campaign/<int:cid>/action/warnings", methods=["POST"])
    @a.login_required
    def action_warnings(cid):
        c = a.get_campaign(cid)
        akey = request.form.get("actor", "")
        if not a.can_act_key(akey, c):
            abort(403)
        return {"ok": True, "warnings": check(cid, akey, request.form)}

    def spend_material(cid, akey, warnings, spends, st=None):
        """Расходуемый дорогой компонент из инвентаря — списать при записи действия; монеты — из кошелька st героя."""
        for w in warnings:
            if w["code"] == "material-ok" and w.get("coins") and st is not None:
                purse = pay_coins(st.get("coins") or {}, w["coins"] * 100)
                if purse is not None:
                    st["coins"] = purse
                    spends.append(f"монеты −{w['coins']} зм")
            if w["code"] == "material-ok" and w.get("item"):
                row = get_db().execute("SELECT * FROM items WHERE id = ?", (w["item"],)).fetchone()
                if row and row["qty"] > 0:
                    if row["qty"] == 1:
                        get_db().execute("DELETE FROM items WHERE id = ?", (row["id"],))
                    else:
                        get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (row["id"],))
                    spends.append(f"{row['name']} −1")

    a.spend_material = spend_material
