"""«Своя на основе» расы: вместе с текстом особенностей копия берёт у основы и то, что сайт считает сам, — КД панциря,
хиты за уровень, оружие дыхания, «Везучий», подсказки к спасброскам и навыкам, черту человека.

Эти числа лежат в записи расы отдельными полями (dnd_data, races_data), формы правки для них нет. Каждое выросло из
особенности: пока она есть у копии, даже под другим названием, расчёт работает; удалили её — пропал и расчёт.
В записи копии: like — id основы, trait_src — из какой особенности основы сделана каждая особенность."""

# поле → особенность основы; у подсказок и подписанных чисел особенность — подпись до двоеточия
FIELD = {"ac_unarmored": "Природный доспех", "hp_per_level": "Дварфийская выдержка", "breath": "Оружие дыхания", "lucky": "Везучий",
         "heavy_ok": "Скорость", "free_feat": "Черта", "asi_choice": "Увеличение характеристик"}
SKILLS = {"variant": "Навыки", "deep": "Познания в выживании", "springtail": "Умелый"}       # навыки на выбор у разновидностей
PICKS = {"race_cantrip": "Заговор", "dwarf_tool": "Владение инструментами"}
ALIAS = {"Дварфская устойчивость": "Дварфийская устойчивость", "Храбрость": "Храбрый", "Сложение гиппопотама": "Сила бегемота",
         "Природный доспех (кора)": "Природный доспех", "модульное золочение": "Модульное золочение"}


def _named(label):
    label = label.split(":")[0].strip()
    return ALIAS.get(label, label)


def pieces(rec):
    """Что сайт считает сам по записи расы или подрасы: [(поле, часть или None, особенность)]."""
    out = [(k, None, FIELD[k]) for k in FIELD if rec.get(k) and k != "ac_unarmored"]
    own = {t[0] for t in rec.get("traits") or []} | set(rec.get("trait_src") or [])
    for x in rec.get("ac_unarmored") or []:
        label = (x[3:] or [""])[0]
        out.append(("ac_unarmored", x, label if label in own else ALIAS.get(label, FIELD["ac_unarmored"])))
    out += [(k, x, _named(x[0])) for k in ("ac_bonus", "init") for x in rec.get(k) or []]
    out += [("atk", x, _named(x)) for x in rec.get("atk") or []]
    out += [("picks", x, x.get("trait") or PICKS.get(x["set"], "")) for x in rec.get("picks") or []]
    out += [("notes", (key, x), _named(x)) for key, v in (rec.get("notes") or {}).items() for x in v]
    out += [("fx", x, x["trait"]) for x in rec.get("fx") or []]
    if rec.get("skill_choices") and rec["id"] in SKILLS:
        out.append(("skill_choices", None, SKILLS[rec["id"]]))
    return out


def _drop(rec, gone):
    """Убирает из записи расчёты, чьих особенностей больше нет."""
    for field, part, trait in pieces(rec):
        if trait not in gone:
            continue
        if part is None:
            rec.pop(field, None)
        elif field == "notes":
            key, text = part
            rec["notes"][key].remove(text)
            if not rec["notes"][key]:
                del rec["notes"][key]
        else:
            rec[field].remove(part)
        if part is not None and not rec[field]:
            del rec[field]


def _gone(rec, base):
    """Особенности основы, которых у копии не осталось."""
    return {t[0] for t in (base or {}).get("traits") or []} - set(rec.get("trait_src") or [])


def finish(rec, base):
    """Копия собрана из основы и правок (homebrew.merge): лишнее от справочной записи и от удалённых особенностей убрать."""
    rec.update(en="", src="Своё", locked_subraces=[], kin=rec.pop("of", "") or rec.get("kin", ""))      # копия варианта — отдельная раса той же крови
    for key in ("ver", "title", "also", "source_url"):
        rec.pop(key, None)
    lost = _gone(rec, base)
    _drop(rec, lost)
    subs = {s["id"]: s for s in base.get("subraces") or []}
    for s in rec["subraces"]:
        s.pop("src", None)
        b = subs.get(s["id"])
        if b:
            _drop(s, _gone(s, b) | (lost - {t[0] for t in b.get("traits") or []}))


def _mark(traits, rec, base):
    """Особенности вида формы → «из какой особенности основы»: то же название; у переименованной в справочнике — по порядку."""
    if rec.get("trait_src"):
        for t, src in zip(traits, rec["trait_src"]):
            t["src"] = src
        return
    names = [t[0] for t in (base or {}).get("traits") or []]
    rest = [n for n in names if all(t["name"] != n for t in traits)]
    for t in traits:
        t["src"] = t["name"] if t["name"] in names else rest.pop(0) if rest else ""


def view(v, rec, base):
    """Вид расы для формы копии: id основы и связь особенностей с ней."""
    v["like"] = base["id"]
    _mark(v["traits"], rec, base)
    subs, recs = {s["id"]: s for s in base.get("subraces") or []}, {s["id"]: s for s in rec.get("subraces") or []}
    for s in v["subraces"]:
        _mark(s["traits"], recs.get(s["id"]) or {}, subs.get(s["id"]))
    return v


def kind_of(race):
    """Для правил «только для дварфов»: копия дварфа — тоже дварф, вариант тифлинга из дополнения (of) — тоже тифлинг."""
    race = race or {}
    return race.get("kin") or race.get("of") or race.get("like") or race.get("id")


def group(race_id):
    """Раса вместе с вариантами: {id} — для правила «расы в отряде не повторяются»."""
    from turntables import dnd_data as D
    top = (D.RACES_BY_ID.get(race_id) or {}).get("of") or race_id
    return {race_id, top} | {r["id"] for r in D.RACES if r.get("of") == top}


def kept(rec, trait):
    """Осталась ли у копии особенность основы trait; у справочной записи — всегда."""
    return "trait_src" not in (rec or {}) or trait in rec["trait_src"]


def names(*recs):
    """Названия особенностей расы и подрасы — и те, под которыми они были у основы копии."""
    return {n for r in recs if r for n in [t[0] for t in r.get("traits") or []] + (r.get("trait_src") or [])}


def has(race, kind, trait):
    """Правило особенности расы kind: действует у неё самой и у её копии, пока особенность не удалили."""
    return kind_of(race) == kind and kept(race, trait)
