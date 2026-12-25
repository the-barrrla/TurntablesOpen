"""Подача повышения уровня: шапка, «Получите автоматически», «Нужно выбрать», итоговая карточка
и «Последние приобретения» на листе. Расчётов правил здесь нет — только то, как показать уже посчитанное в app.py."""
import json

from . import classes_data, dnd_data, hero_gifts, multiclass, proficiencies


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def always_label(sp):
    """Название умения, которое дало «всегда подготовленное» заклинание (если калькулятор его знает)."""
    src, tail = sp.get("source") or "", " — всегда подготовлено"
    return src[:-len(tail)] if src.endswith(tail) else ""


def spell_origin(sp, has_sub=True, class_feats=()):
    """Откуда заклинание, которое приходит само: sub — подкласс (всегда подготовлено), race — раса, feature — умение.
    class_feats — названия умений самого класса: их заклинания не приписываются подклассу."""
    tag = sp.get("tag") or ""
    if tag.startswith("всегда подготовлено"):
        return "sub" if has_sub and always_label(sp) not in class_feats else "feature"
    return "race" if tag == "раса" else "feature"


def class_feat_names(calc, level):
    """Названия умений класса (не подкласса) до уровня включительно."""
    return {f[1] for f in classes_data.features_up_to(calc["cls"]["id"], None, level)}


def gets(data, cid, sub, new):
    """Что даст уровень new класса cid — короткий список для карточки «Какой класс растёт»."""
    out = []
    for f in classes_data.features_at(cid, sub, new):
        if "величение характеристик" not in f[1] and f[1] != "Использование заклинаний" and f[1] not in out:
            out.append(f[1])
    if new in classes_data.asi_levels(cid):
        out.append("Черта или +2 к характеристикам")
    after = multiclass.raised(data, multiclass.as_class(data, cid), cid)
    (a, pa), (b, pb) = multiclass.slots_for(multiclass.classes(data)), multiclass.slots_for(multiclass.classes(after))
    out += [f"Ячейки {i + 1} круга: {a[i] if i < len(a) else 0} → {n}" for i, n in enumerate(b) if n > (a[i] if i < len(a) else 0)]
    if pb and pb != pa:
        out.append(f"Ячейки договора: {pb[0]} × {pb[1]} круг")
    out.append(f"Кость хитов к{dnd_data.CLASSES_BY_ID[cid]['hit_die']}")
    return out


def class_cards(ch, mode, asked="", closed=()):
    """Блок «Какой класс растёт» (мультикласс): {"cid" — кто растёт, "show" — показывать ли блок, "own" — классы героя, "all" — какие можно
    взять новыми, "fresh" — выбранный новый, "why" — почему спрошенный класс взять нельзя, "note"}. mode — настройка кампании."""
    data, calc = ch["data"], ch["calc"]
    mine = multiclass.parts(calc)
    have = [p["cls"]["id"] for p in mine]
    scores = {a["id"]: a["score"] for a in calc["abilities"]}
    book, names = mode == multiclass.BOOK, {a["id"]: a["name"] for a in dnd_data.ABILITIES}

    def need(cid):
        low = {tuple(g) for g, _ in multiclass.missing(cid, scores)}
        return "; ".join(" или ".join(f"{names[a]} {scores.get(a, 10)}" for a in g) + (", нужно\u00a013" if book and g in low else "")
                         for g in map(tuple, multiclass.REQ.get(cid) or []))
    weak = [p["cls"]["name"] for p in mine if book and multiclass.missing(p["cls"]["id"], scores)]
    rest = [{"id": c["id"], "name": c["name"], "why": need(c["id"]), "ok": not weak and not (book and multiclass.missing(c["id"], scores))}
            for c in dnd_data.CLASSES if c["id"] not in have and c["id"] not in closed] if mode != multiclass.OFF else []
    last = multiclass.full_path(data)[-1:] or have[:1]
    free = {o["id"] for o in rest if o["ok"]}
    cid = asked if asked in have or asked in free else last[0]
    why = ""
    if asked and asked != cid and asked in dnd_data.CLASSES_BY_ID and mode != multiclass.OFF:
        why = f"{dnd_data.CLASSES_BY_ID[asked]['name']}: " + ("этот класс в кампании выключен." if asked in closed else f"по правилам книги не хватает характеристик ({need(asked)}).")
    if weak:
        why = "По правилам книги новый класс взять нельзя: характеристик не хватает и для нынешнего класса (" + ", ".join(weak) + ")."
    own = [{"id": p["cls"]["id"], "name": p["cls"]["name"], "old": p["level"], "new": p["level"] + 1, "on": p["cls"]["id"] == cid,
            "sub": (p.get("subclass") or {}).get("name") or "", "gets": gets(data, p["cls"]["id"], (p.get("subclass") or {}).get("id"), p["level"] + 1)}
           for p in mine]
    fresh = {"id": cid, "name": dnd_data.CLASSES_BY_ID[cid]["name"], "gets": gets(data, cid, "", 1)} if cid not in have else None
    note = ""
    if book and rest:
        note = "По правилам книги характеристики проверены и у нынешних классов: " + "; ".join(f"{p['cls']['name']} — {need(p['cls']['id'])}" for p in mine) + "."
    return {"cid": cid, "show": len(mine) > 1 or bool(rest), "own": own, "all": rest, "free": len(free), "fresh": fresh, "why": why, "note": note,
            "book": book, "open": bool(fresh) or bool(asked and why)}


def class_profs(calc, cid):
    """Владения нового класса: {"give": [названия], "had": [что уже было], "no": [что вторым классом не даётся]}."""
    known = proficiencies.index()
    fixed, picks = multiclass.PROF.get(cid) or ([], [])
    ids = list(fixed) + list(multiclass.SECRET.get(cid) or [])
    had = (calc.get("proficiencies") or {}).get("owned") or {}

    def name(i):
        n = known[i]["name"] if i in known else i
        return n[:1].lower() + n[1:]
    full = proficiencies.rules().get("class:" + cid) or {}
    no = ["спасброски"] + [name(i) for i in full.get("fixed") or [] if i not in ids and i not in had and not i.startswith("save:")]
    skills = next((c["n"] for c in full.get("choices") or [] if c["key"] == "skills"), 0)
    mine = next((p[1] for p in picks if p[0] == "skills"), 0)
    if skills > mine:
        no.append(f"навыки: {mine} вместо {skills}" if mine else "навыки")
    return {"give": [name(i) for i in ids if i not in had], "had": [name(i) for i in ids if i in had], "no": no}


ORIGIN_WORDS = {"sub": "от подкласса", "race": "от расы", "feature": "от умений"}


def debts(plan, wizard=False):
    """Решения игрока на этом уровне — строки блока «Нужно выбрать»: [{"key", "name", "need", "optional", "hint"}].
    need — сколько выбрать (0 — одно решение без счёта); optional — можно пропустить. Выборы, которые откроет
    подкласс или черта, здесь не перечислены: страница добавляет их в список сама, когда они появляются."""
    out = []

    def add(key, name, need=0, optional=False, hint=""):
        out.append({"key": key, "name": name, "need": need, "optional": optional, "hint": hint})
    if plan["hp_policy"] != "avg" or plan["hp_manual"]:
        add("hp", "Хиты", hint="среднее" if plan["hp_policy"] == "avg" else
            f"бросок к{plan['die']}" + (" или среднее" if plan["hp_policy"] != "roll" else ""))
    for pk in plan.get("prof_picks") or []:
        add("pick-" + pk["set"], pk["name"], pk["need"], bool(pk.get("optional")))
    if plan["needs_sub"]:
        add("sub", plan["sub_label"], hint="один вариант")
    for pk in plan["picks"]:
        if pk.get("need"):
            add("pick-" + pk["set"], pk["name"], pk["need"], bool(pk.get("optional")))
    if plan["asi"]:
        add("asi", "Увеличение характеристик" + (" или черта" if plan["feat_ok"] else ""), hint="одно решение")
    if plan["expertise_n"]:
        add("exp", "Компетентность", plan["expertise_n"])
    if plan["new_inf"]:
        add("inf", "Инфузии", plan["new_inf"])
    if not plan["needs_sub"]:
        if plan["new_cantrips"]:
            add("cantrips", "Заговоры", plan["new_cantrips"])
        if plan["new_spells"]:
            add("spells", "Заклинания в книгу" if wizard else "Заклинания", plan["new_spells"])
    if plan["text_choices"]:
        add("text", "Ваш выбор", len(plan["text_choices"]), True)
    return out


def to_choose(plan):
    """Сколько обязательных решений ждёт игрока на этом уровне — столько строк без «по желанию» в «Нужно выбрать»."""
    return sum(1 for d in debts(plan) if not d["optional"] and not (d["key"] == "hp" and plan["hp_policy"] == "avg"))


def spell_card(sp, calc, prepared, level):
    """Карточка заклинания, которое пришло само: {"sp", "src" — откуда, "why" — почему, "kind": sub | race | feature}.
    prepared — класс готовит заклинания (жрец, друид, паладин, изобретатель); level — уровень, на котором оно пришло."""
    cls, sub = calc["cls"], calc.get("subclass") or {}
    kind, tag, label = spell_origin(sp, bool(sub), class_feat_names(calc, level)), sp.get("tag") or "", always_label(sp)
    if tag.startswith("всегда подготовлено"):
        src = sub["name"] if kind == "sub" else (label or cls["name"])
        why = "всегда подготовлено — места среди подготовленных не занимает" if prepared else \
            "всегда при вас — в число известных не входит"
        if kind == "sub" and label and label != sub["name"]:
            why = f"{label}: {why}"
        if " — вместо " in tag:
            why += "; " + tag.split(" — ", 1)[1]
    elif kind == "race":
        src = (calc.get("race") or {}).get("name") or "Раса"
        why = f"врождённое заклинание расы — открывается на {level} уровне"
    elif tag == "умение класса":
        src, why = cls["name"], "заговор от умения — сверх выбранных заговоров"
    else:
        src, _, note = tag.partition(" — ")
        why = note or "даёт умение — выбирать не нужно"
    return {"sp": sp, "src": src, "why": why, "kind": kind}


def auto_cards(calc, plan):
    """Карточки блока «Получите автоматически»: умения и заклинания, которые придут сами, — с источником и причиной.
    {"features": [{"name", "desc", "is_sub", "src", "why"}], "spells": [{"sp", "src", "why", "kind"}]}"""
    cls, sub = calc["cls"], calc.get("subclass") or {}
    feats = [{"name": name, "desc": desc, "is_sub": bool(is_sub), "src": sub.get("name") if is_sub and sub else cls["name"],
              "why": f"{'умение подкласса' if is_sub else 'умение класса'} на {lvl} уровне"}
             for lvl, name, desc, _meta, is_sub in plan["features"]]
    spells = [spell_card(sp, calc, plan["prepared"], plan["hero_new"] if sp.get("tag") == "раса" else plan["new"]) for sp in plan["auto_spells"]]
    return {"features": feats, "spells": spells}


def gist(calc, plan):
    """Короткое резюме уровня для шапки: [{"key", "text"}] — «Хиты +7 · новое умение · 2 заклинания от подкласса».
    Хиты до броска показаны формулой (к8+2); страница подставит число, когда игрок впишет бросок."""
    cid_, sid = calc["cls"]["id"], (calc.get("subclass") or {}).get("id")
    if plan["hp_policy"] == "avg":
        hp = f"Хиты +{max(1, plan['avg'] + plan['con']) + plan['per_level']}"
    else:
        hp = f"Хиты +к{plan['die']}" + (dnd_data.fmt_mod(plan["con"]) if plan["con"] else "") + \
             (f"+{plan['per_level']}" if plan["per_level"] else "")
    out = [{"key": "hp", "text": hp}]
    n = len(plan["features"])
    if n:
        out.append({"key": "feat", "text": "новое умение" if n == 1 else
                    f"{n} {plural(n, 'новое умение', 'новых умения', 'новых умений')}"})
    auto = plan["auto_spells"]
    if auto:
        own = class_feat_names(calc, plan["new"])
        kinds = {spell_origin(sp, bool(sid), own) for sp in auto}
        tail = ORIGIN_WORDS[next(iter(kinds))] if len(kinds) == 1 else "без выбора"
        n = len(auto)
        out.append({"key": "auto", "text": (f"{n} " if n > 1 else "") + plural(n, "заклинание", "заклинания", "заклинаний") + " " + tail})
    was = dnd_data.max_spell_level(cid_, sid, plan["old"]) if plan["old"] else 0
    if plan["max_spell_level"] > was:
        out.append({"key": "circle", "text": f"открыт {plan['max_spell_level']} круг заклинаний"})
    p_old, p_new = 2 + (plan["hero_old"] - 1) // 4, 2 + (plan["hero_new"] - 1) // 4
    if p_new != p_old:
        out.append({"key": "prof", "text": f"бонус мастерства +{p_new}"})
    n = to_choose(plan)
    if n:
        out.append({"key": "choose", "text": f"нужно выбрать: {n}"})
    return out


# ---------- итог применённого повышения: хранится в levelups.summary, показывается карточкой после сохранения ----------
def prepares(cls_id, sub_id=None):
    """Готовит ли класс заклинания из всего своего списка (жрец, друид, паладин, изобретатель и такие же свои классы и подклассы)."""
    key = dnd_data.prep_of(cls_id, sub_id)
    return bool(key) and key not in dnd_data.BOOK_CLASSES


def upgrade(db):
    """Колонки заявок на повышение: summary — итог применённого уровня (JSON, см. result); seen — что из нового
    игрок уже отметил прочитанным в листе (JSON-список ключей, см. gains)."""
    cols = {r[1] for r in db.execute("PRAGMA table_info(levelups)")}
    for col in ("summary", "seen"):
        if col not in cols:
            db.execute(f"ALTER TABLE levelups ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")


def result(ch, plan, calc_new, rows, parts, hp):
    """Итог повышения для levelups.summary: рост чисел и полученное. ch — герой до сохранения, calc_new — расчёт после,
    rows — строки «было → стало» (app.levelup_summary по сохранённым данным), parts — что выбрал игрок (строки журнала),
    hp — {"old", "new", "roll", "avg"}. Правила здесь не считаются: всё берётся из готовых расчётов."""
    calc, all_new = ch["calc"], calc_new
    calc_new = multiclass.part(all_new, plan["cls_id"]) or all_new
    cls_id, sub = calc_new["cls"]["id"], calc_new.get("subclass") or {}
    had_sub = bool(calc.get("subclass"))
    out_rows = []
    for r in rows:
        if r.get("key") == "hp":
            out_rows.append({"name": r["name"], "old": hp["old"], "new": hp["new"], "key": "hp"})
        else:
            out_rows.append({"name": r["name"], "old": r["old"], "new": r["new"]})
    was = {a["id"]: a["score"] for a in calc["abilities"]}
    names = {a["id"]: a["name"] for a in dnd_data.ABILITIES}
    out_rows += [{"name": names[a["id"]], "old": was[a["id"]], "new": a["score"]}
                 for a in calc_new["abilities"] if a["score"] != was.get(a["id"], a["score"])]
    # умения нового уровня; подкласс, выбранный сейчас, приносит и свои умения прежних уровней
    feats = [{"lvl": f[0], "name": f[1], "sub": bool(f[4])} for f in classes_data.features_up_to(cls_id, sub.get("id"), plan["new"])
             if (f[0] == plan["new"] or (f[4] and not had_sub)) and not (calc_new["gifts"]["style_off"] and hero_gifts.is_style(f))]
    had = {sp["id"] for sp in calc["spells"]}
    spells = []
    common = [sp for sp in all_new["spells"] if sp.get("by") == [""]]       # мультикласс: заклинания расы и черт
    had |= {sp["id"] for sp in (ch.get("whole_calc") or calc)["spells"]} & {sp["id"] for sp in common}
    for sp in calc_new["spells"] + common:
        if sp["id"] in had:
            continue
        if sp.get("tag"):
            c = spell_card(sp, calc_new, prepares(cls_id, sub.get("id")), plan["hero_new"] if sp["tag"] == "раса" else plan["new"])
            spells.append({"id": sp["id"], "auto": True, "src": c["src"], "why": c["why"]})
        else:
            spells.append({"id": sp["id"], "auto": False, "src": "ваш выбор", "why": ""})
    multi = {"cls": cls_id, "cls_from": plan["old"], "cls_to": plan["new"], "class_name": all_new["class_name"]} if plan["multi"] else {}
    return {"v": 1, "from": plan["hero_old"], "to": plan["hero_new"], "of": cls_id, **multi,          # of — какой класс рос: gains() сверяет с нынешним
            "hp": {"old": hp["old"], "new": hp["new"], "gain": hp["new"] - hp["old"], "roll": hp["roll"], "avg": bool(hp["avg"])},
            "rows": out_rows, "features": feats, "spells": spells, "chosen": list(parts)}


def load(row):
    """Итог из строки levelups: словарь result или None (повышения, применённые до появления итога)."""
    try:
        done = json.loads(row["summary"] or "") if "summary" in row.keys() else None
    except ValueError:
        done = None
    return done if isinstance(done, dict) and done.get("to") else None


def done_view(done, calc):
    """Итог для показа: умения — с источником и описанием, заклинания — с названием и кругом.
    calc — нынешний расчёт героя: по нему находятся тексты умений (класс и подкласс могли измениться — тогда без текста)."""
    # у мультикласса — тот класс, который рос; итоги, записанные до второго класса, — о первом
    calc = multiclass.part(calc, done.get("cls") or (calc.get("cls") or {}).get("id")) or calc
    cls, sub = calc.get("cls") or {}, calc.get("subclass") or {}
    texts = {(f[0], f[1], bool(f[4])): f[2] for f in classes_data.features_up_to(cls.get("id"), sub.get("id"), 20)} if cls else {}
    feats = [{"key": f"f:{f['lvl']}:{f['name']}", "name": f["name"], "lvl": f["lvl"], "is_sub": f["sub"],
              "src": (sub.get("name") if f["sub"] and sub else cls.get("name")) or "",
              "why": f"{'умение подкласса' if f['sub'] else 'умение класса'} на {f['lvl']} уровне",
              "desc": texts.get((f["lvl"], f["name"], f["sub"]), "")} for f in done.get("features", [])]
    spells = []
    for s in done.get("spells", []):
        sp = dnd_data.SPELLS_BY_ID.get(s["id"])
        if sp:
            spells.append({"key": f"s:{s['id']}", "sp": sp, "auto": s.get("auto"), "src": s.get("src", ""), "why": s.get("why", "")})
    grew = "" if not done.get("cls") or not cls else f"{cls['name']} {done['cls_from']} → {done['cls_to']}" if done.get("cls_from") else f"{cls['name']} 1, новый класс"
    return {"from": done["from"], "to": done["to"], "cls": cls, "sub": sub, "grew": grew, "fresh": bool(done.get("cls")) and not done.get("cls_from"),
            "class_name": done.get("class_name") or "", "hp": done.get("hp") or {}, "rows": done.get("rows", []),
            "features": feats, "spells": spells, "chosen": done.get("chosen", [])}


# ---------- «Последние приобретения» листа героя: «Новое с N-го уровня» с отметками «прочитано» и история по уровням ----------
def seen_of(row):
    """Ключи прочитанного из строки levelups."""
    try:
        seen = json.loads(row["seen"] or "[]") if "seen" in row.keys() else []
    except ValueError:
        seen = []
    return set(seen) if isinstance(seen, list) else set()


def _still(done, calc, full):
    """Итог повышения глазами нынешнего листа: умения, которые у героя есть и сейчас, или None — итог записан при другом
    классе (класс потом сменили в редакторе) и листу не годится: он называет умения, которых у героя уже нет."""
    lv = done["to"]
    now = full[lv - 1] if 0 < lv <= len(full) else (calc.get("cls") or {}).get("id")
    was = done.get("of") or done.get("cls")
    if was and was != now:
        return None
    own = multiclass.part(calc, now) or calc
    have = {(f[0], f[1], bool(f[4])) for f in classes_data.features_up_to(now, (own.get("subclass") or {}).get("id"), 20)} if now else set()
    feats = [f for f in done.get("features", []) if (f["lvl"], f["name"], bool(f["sub"])) in have]
    if not was and done.get("features") and not feats:          # старые итоги класс не называют: ни одного умения в таблице нет — класс другой
        return None
    return feats


def gains(db, ch):
    """Для листа героя: {"new": последнее повышение, которое принесло умения или заклинания, или None, "history": всё по уровням}.
    new — {"lid", "from", "to", "features", "spells", "unread", "total"}; у умений и заклинаний read — отмечено ли прочитанным.
    history — от нового уровня к первому: где итог повышения сохранён, оттуда; где нет (уровни до появления итога
    или герой создан сразу высокого уровня) — умения по таблице класса."""
    calc = ch["calc"]
    if not calc.get("cls"):
        return None
    level, by_level, path = calc["level"], {}, multiclass.full_path(ch["data"])
    mine = {sp["id"] for p in multiclass.parts(calc) for sp in p.get("spells") or []} | {sp["id"] for sp in calc.get("spells") or []}
    for row in db.execute("SELECT * FROM levelups WHERE character_id = ? AND status = 'done' ORDER BY id DESC", (ch["id"],)):
        done = load(row)
        if not done or done["to"] > level or done["to"] in by_level:
            continue
        feats = _still(done, calc, path)
        if feats is None:          # класс с тех пор сменили: уровень показывается по таблице нынешнего класса
            continue
        view = done_view({**done, "features": feats, "spells": [s for s in done.get("spells", []) if s["id"] in mine]}, calc)
        view["lid"], view["seen"] = row["id"], seen_of(row)
        by_level[done["to"]] = view
    new = None
    for lv in sorted(by_level, reverse=True):      # последнее повышение, которое принесло умения или заклинания
        top = by_level[lv]
        items = top["features"] + top["spells"]
        if items:
            for it in items:
                it["read"] = it["key"] in top["seen"]
            new = {"lid": top["lid"], "from": top["from"], "to": top["to"], "features": top["features"], "spells": top["spells"],
                   "unread": sum(1 for it in items if not it["read"]), "total": len(items)}
            break
    # у мультикласса каждый уровень героя — уровень одного из классов
    full, multi = multiclass.full_path(ch["data"]), bool(calc.get("classes"))
    history = []
    for lv in range(level, 0, -1):
        cls_id = full[lv - 1] if lv <= len(full) else calc["cls"]["id"]
        own_lv, own = full[:lv].count(cls_id) if multi else lv, multiclass.part(calc, cls_id) or calc
        sub_id = (own.get("subclass") or {}).get("id")
        of = f"{own['cls']['name']} {own_lv}" if multi else ""
        v = by_level.get(lv)
        if v:
            history.append({"level": lv, "cls": of, "lid": v["lid"], "saved": True, "features": [f["name"] for f in v["features"]],
                            "spells": [c["sp"]["name"] for c in v["spells"]], "chosen": v["chosen"], "hp": v["hp"].get("gain")})
        else:
            names = [f[1] for f in classes_data.features_at(cls_id, sub_id, own_lv) if not (calc["gifts"]["style_off"] and hero_gifts.is_style(f))]
            if names:
                history.append({"level": lv, "cls": of, "lid": None, "saved": False, "features": names, "spells": [], "chosen": [], "hp": None})
    return {"new": new, "history": history} if new or history else None


def mark_seen(db, row, calc, keys, everything=False):
    """Отметить прочитанным: keys — ключи умений и заклинаний этого повышения, everything — всё сразу.
    Возвращает, сколько осталось непрочитанного."""
    done = load(row)
    if not done:
        return 0
    view = done_view(done, calc)
    valid = [it["key"] for it in view["features"] + view["spells"]]
    seen = seen_of(row) | (set(valid) if everything else {k for k in keys if k in valid})
    db.execute("UPDATE levelups SET seen = ? WHERE id = ?", (json.dumps(sorted(seen), ensure_ascii=False), row["id"]))
    return sum(1 for k in valid if k not in seen)
