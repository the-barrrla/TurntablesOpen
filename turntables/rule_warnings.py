"""Предупреждения по правилам в «⚡ Действии».

- Бонусным действием уже наложено заклинание — «В этот ход можно только заговор временем действия» (и в обратную сторону);
- дорогие компоненты: «Нужны алмазы за 300 зм — в инвентаре есть / нет»; расходуемый компонент списывается при записи;
- тот же эффект уже действует на цели: «Благословение не складывается»;
- «Контрзаклинание» и «Рассеивание магии» против высокого круга: «Нужна проверка: Сл 10 + круг = 15»;
- доспех без владения: заклинания накладывать нельзя (в листе — серым с причиной).
Предупреждение никогда не запрещает: «Всё равно записать» — действие записывается с пометкой «на решение Мастеру».

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, request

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


def unproficient_armor(items, calc):
    """Надетый доспех или щит, которым герой не владеет, — название или ''."""
    owned = (calc.get("proficiencies") or {}).get("owned", {})
    for i in items:
        d = i.get("data") or {}
        if not d.get("equipped") or i["kind"] not in ("armor", "shield"):
            continue
        cat = "shield" if i["kind"] == "shield" else d.get("armor_cat") or ""
        if cat and f"armor:{cat}" not in owned:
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
        if sp and sp.get("material"):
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
            slot = f.get("slot", "")
            slot_lvl = int(slot) if slot.isdigit() else (a.tracker_view(ch)["pact"]["level"] if slot == "pact" and ch and a.tracker_view(ch).get("pact") else sp["level"])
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

    def spend_material(cid, akey, warnings, spends):
        """Расходуемый дорогой компонент из инвентаря — списать при записи действия."""
        for w in warnings:
            if w["code"] == "material-ok" and w.get("item"):
                row = get_db().execute("SELECT * FROM items WHERE id = ?", (w["item"],)).fetchone()
                if row and row["qty"] > 0:
                    if row["qty"] == 1:
                        get_db().execute("DELETE FROM items WHERE id = ?", (row["id"],))
                    else:
                        get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (row["id"],))
                    spends.append(f"{row['name']} −1")

    a.spend_material = spend_material
