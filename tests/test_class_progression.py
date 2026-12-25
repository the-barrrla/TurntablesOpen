"""Раздел 13: полный проход повышения — каждый класс × подкласс × уровень 1 → 20 через настоящий обработчик.

На каждом шаге делаются обязательные выборы плана (подкласс, приёмы, воззвания, заклинания, увеличение характеристик…),
повышение принимается, уровень растёт; на 20 уровне лист, ресурсы и паспорт класса считаются без ошибок.
Сколько выбрано относительно положенного («долги выбора») проверит раздел 9.
"""
import json
import time
from common import *  # noqa: F401,F403
from turntables import classes_data as C
from turntables import dnd_data as D
from turntables.book_rules import is_hb

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]
ORDER = ["str", "dex", "con", "int", "wis", "cha"]
BASE = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
PRIMARY = {"barbarian": "str", "bard": "cha", "cleric": "wis", "druid": "wis", "fighter": "str", "monk": "dex",
           "paladin": "str", "ranger": "dex", "rogue": "dex", "sorcerer": "cha", "warlock": "cha", "wizard": "int",
           "artificer": "int"}


def abilities(cls):
    """Стандартный набор: лучшее значение — в основную характеристику класса."""
    p = PRIMARY[cls]
    order = [p] + [a for a in ORDER if a != p]
    return dict(zip(order, sorted(BASE.values(), reverse=True)))


def first_options(set_id, slot, calc, data, n):
    return [o["id"] for o in A.pick_options(set_id, slot, calc, data)][:n]


def fill_level1(data):
    """Выборы 1 уровня, которые делают в конструкторе: навыки и владения, боевой стиль, избранный враг, заговоры…"""
    from turntables import proficiencies as PR
    res = PR.resolve(data)
    picks = data.setdefault("proficiency_choices", {})
    for c in res["choices"]:
        if not c.get("optional") and len(c["selected"]) < c["n"]:
            picks[c["id"]] = [x for x in c["pool"] if x not in res["owned"]][:c["n"]]
            res["owned"].update({x: [c["label"]] for x in picks[c["id"]]})
    data = A.clean_character_data(data)
    for _ in range(3):
        calc = D.compute(data)
        changed = False
        for set_id, slot in calc["slots"].items():
            have = len(data.setdefault("choices", {}).get(set_id, []))
            if slot["n"] and have < slot["n"]:
                data["choices"].setdefault(set_id, []).extend(
                    x for x in first_options(set_id, slot, calc, data, slot["n"] - have) if x not in data["choices"].get(set_id, []))
                changed = True
        if not changed:
            break
    return data


def form_for(plan, sub):
    form = {"csrf_token": gm.t, "hp_mode": "avg"}
    picks, magic = plan["picks"], plan
    if plan["needs_sub"]:
        form["subclass"] = sub
        opt = next(x for x in plan["sub_options"] if x["id"] == sub)
        picks, magic = opt["picks"], opt["magic"]
    for pk in picks:
        if pk["need"]:
            known = {k["id"] if isinstance(k, dict) else k for k in pk.get("known", [])}
            form[f"pick:{pk['set']}"] = [o["id"] for o in pk["options"] if o["id"] not in known and (not o.get("needs_set") or o["needs"] in form.get(f"pick:{o['needs_set']}", []))][:pk["need"]]
    if plan["asi"]:
        score = {a["id"]: a["score"] for a in plan["_calc"]["abilities"]}
        form.update(asi_mode="plus2", a1=next((a for a in ORDER if score[a] <= 18), "str"))
        if all(score[a] > 18 for a in ORDER):
            form.update(asi_mode="feat", feat=next(f["id"] for f in D.FEATS if f["id"] not in plan["_data"].get("feats", [])))
    taken = {v for k, vals in form.items() if k.startswith("pick:") for v in vals}   # не то же, что выбрано в блоках умений
    cantrips = [s["id"] for s in magic["spells"] if s["level"] == 0 and s["id"] not in taken][:magic["new_cantrips"]]
    spells = [s["id"] for s in sorted(magic["spells"], key=lambda s: (bool(s.get("exception")), -s["level"]))
              if s["level"] >= 1 and s["id"] not in taken][:magic["new_spells"]]
    if cantrips or spells:
        form["spell"] = cantrips + spells
    if plan["new_inf"]:
        form["infusion"] = [i["id"] for i in plan["infusions"]][:plan["new_inf"]]
    if plan["expertise_n"]:
        form["expertise"] = [s["id"] for s in plan["prof_skills"]][:plan["expertise_n"]]
    return form


def walk(cls, sub):
    """Герой cls/sub от 1 до 20 уровня через обработчик повышения. Возвращает данные героя на 20 уровне."""
    cl = D.CLASSES_BY_ID[cls]
    race = next(s for s in cl["subclasses"] if s["id"] == sub).get("only") or "human"   # бушующий в бою — дварф
    subrace = (D.RACES_BY_ID[race].get("subraces") or [{}])[0].get("id") if race != "human" else None
    data = {"race": race, "subrace": subrace, "class": cls, "level": 1, "abilities_base": abilities(cls), "background": "sage",
            "subclass": sub if cl["subclass_level"] <= 1 else ""}
    data = fill_level1(A.clean_character_data(data))
    ch = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
           " VALUES (?, 1, ?, ?, ?, ?, 1)", (cid, f"{cls}/{sub}", json.dumps(data), A.now(), A.now()))
    for level in range(1, 20):
        lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)",
                (cid, ch, level, A.now()))
        with A.app.app_context():
            plan = A.levelup_plan({"id": ch, "name": "Проба", "data": data, "calc": D.compute(data), "owner_id": 1,
                                   "campaign_id": cid})
        plan["_calc"], plan["_data"] = D.compute(data), data
        r = gm.post(f"/levelup/{lid}", data=form_for(plan, sub))
        with gm.session_transaction() as s:     # страницы не открываются — сообщения «теперь N уровня» не копим
            s.pop("_flashes", None)
        data = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])
        if r.status_code != 302 or data["level"] != level + 1:
            errs = [m for m in r.get_data(as_text=True).split('class="flash') if "error" in m[:20]]
            raise AssertionError(f"{cls}/{sub}: повышение {level} → {level + 1} не принято: {errs[:2]}")
        debts = choice_debts(data)
        assert not debts, f"{cls}/{sub} {level + 1} ур.: после повышения остались долги выбора: {debts}"
    return data


def choice_debts(data):
    """Долги выбора после повышения, где сделано всё обязательное: заклинания, наборы, компетентность, инфузии."""
    calc, out = D.compute(data), []
    cnt = A.spell_counts(calc, data)
    # выученное раньше заклинание, которое позже выдало умение (например, «Цепи Карцери» колдуна), освобождает
    # место — это возможность выбрать другое, а не долг повышения
    granted = {sp["id"] for sp in calc["spells"] if sp.get("tag")}
    freed = sum(1 for i in set(data.get("spell_ids", [])) & granted if D.SPELLS_BY_ID[i]["level"] > 0)
    cnt["have_s"] += min(freed, max(0, cnt["want_s"] - cnt["have_s"])) if cnt["want_s"] is not None else 0
    for label, have, want in (("заговоры", cnt["have_c"], cnt["want_c"]), ("заклинания", cnt["have_s"], cnt["want_s"])):
        if want is not None and (have < want or (have > want and not cnt["wizard"])):
            out.append(f"{label} {have} из {want}")
    for set_id, slot in calc["slots"].items():
        spec = A.class_options.OPTIONS[set_id]
        if slot["n"] and not spec.get("optional") and spec["type"] != "ability" and set_id != "dwarf_tool":   # инструменты — в «Владениях»
            have = len(calc["chosen"].get(set_id, []))
            avail = len(A.pick_options(set_id, slot, calc, data)) + have
            if have < min(slot["n"], avail):
                out.append(f"{spec['name']} {have} из {slot['n']}")
    cid_, sid = data["class"], data.get("subclass") or None
    if len(set(data.get("expertise", []))) != A.expertise_allowed(cid_, sid, data["level"]):
        out.append("компетентность")
    if cid_ == "artificer" and len(data.get("infusions", [])) != A.infusions_known(data["level"]):
        out.append("инфузии")
    return out


def main():
    t0 = time.time()
    total = 0
    for cls in D.CLASSES:
        for sub in cls["subclasses"]:
            if is_hb(sub):              # архетипы homebrew проходят в tests/homebrew_util.py
                continue
            data = walk(cls["id"], sub["id"])
            calc = D.compute(data)
            assert calc["level"] == 20 and calc["subclass"]["id"] == sub["id"], (cls["id"], sub["id"])
            assert D.resource_presets(data, calc) is not None and C.scaling(cls["id"], sub["id"], 20, {})
            assert len(calc["spells"]) >= (1 if cls["id"] in D.FULL_CASTERS else 0), (cls["id"], sub["id"], "без заклинаний")
            total += 1
    ok(total == 118, f"118 подклассов прошли 1 → 20 через обработчик повышения ({time.time() - t0:.0f} с)")
    print("ALL OK")


if __name__ == "__main__":
    main()
