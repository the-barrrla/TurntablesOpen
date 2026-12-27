"""«Обновить из LSS»: свежий файл Long Story Short — в уже созданного героя (разбор файла — turntables/lss_import.py).

Сайт сравнивает героя с файлом и показывает только разницу, строка за строкой: «сейчас → в файле». Применяется лишь
отмеченное. Что по умолчанию:
  новое и изменившееся в файле — отмечено;
  чего в файле нет (вещь, заклинание, навык) — не отмечено: добытое за столом в LSS могли не записать;
  имя, «похоже, но не точно» и текст, который затёр бы написанное на сайте, — не отмечены.
Не трогаются: портрет, текущие хиты, ячейки, счётчики, состояния, надетое и настройка, неопознанные вещи и книги.

Характеристики подгоняются к итогу LSS через «прибавки» (как повышение характеристик при новом уровне), а при смене
расы — через базу. Хиты, КД и скорость, если сайт считает иначе, — своими числами героя, как при загрузке.
Правила сохранения те же, что у редактора листа (app.character_edit): записки нулевой сессии, выключенные расы и
подклассы, «не по правилам» — игрок сначала видит сам, потом вопрос уходит Мастеру; прежний лист — в истории изменений.

Страницы: /character/<id>/update-lss (файл → выбор героя → разница), /character/<id>/update-lss/apply.
Подключение: install(app_module) в app.py после lss_import.
"""
import copy
import hashlib
import json
import secrets

from flask import abort, flash, redirect, render_template, request, url_for

from turntables import book_rules
from turntables import dnd_data as D
from turntables import hero_lock
from turntables import inventory as I
from turntables import lss_import as L
from turntables import lss_values
from turntables import passed_levels
from turntables import multiclass as MC
from turntables import proficiencies as P

GROUPS = (("main", "Основное"), ("abil", "Характеристики"), ("prof", "Навыки и владения"), ("spell", "Заклинания"),
          ("item", "Снаряжение и монеты"), ("text", "Тексты"))
MARK = {0: "нет", 1: "владение", 2: "компетентность"}
TEXTS = (("personality.traits", "Черты характера"), ("personality.ideals", "Идеалы"), ("personality.bonds", "Привязанности"),
         ("personality.flaws", "Слабости"), ("backstory", "История героя"), ("age", "Возраст"), ("appearance.height", "Рост"),
         ("appearance.weight", "Вес"), ("appearance.eyes", "Глаза"), ("appearance.skin", "Кожа"), ("appearance.hair", "Волосы"),
         ("appearance.description", "Внешность"), ("features", "Выбранные умения"), ("notes", "Заметки"),
         ("equipment", "Старый текстовый список снаряжения"))


# ---------- что в файле и что у героя ----------

def _get(data, path):
    a, _, b = path.partition(".")
    return str(((data.get(a) or {}).get(b) if b else data.get(a)) or "")


def _put(data, path, value):
    a, _, b = path.partition(".")
    if b:
        data[a] = dict(data.get(a) or {}, **{b: value})
    else:
        data[a] = value


def _flat(s):
    return " ".join(str(s or "").split())


def _marks(calc):
    """{навык: 0 | 1 | 2} у героя сайта."""
    return {s["id"]: 2 if s.get("expert") else 1 if s.get("prof") else 0 for s in calc["skills"]}


def _scores(calc):
    return {a["id"]: a["score"] for a in calc["abilities"]}


def file_facts(h):
    """То, чего нет в готовом герое lss_import.build: что именно записано в файле, а не досчитано сайтом."""
    d, wrap = h["data"], h["wrap"]
    text, val = d.get("text") or {}, lss_values.read(d)
    found, _rest, _feats = L.parse_prof(L.doc_paras(text.get("prof")))
    raw_name = d.get("name")
    return {"name": L._str(raw_name.get("value") if isinstance(raw_name, dict) else raw_name, 100),
            "level": L._int(L._val((d.get("info") or {}).get("level")), 0, 0, 20),
            "scores": {a: v for a, v in val["scores"].items() if v},
            "skills": {s: v for s, v in val["skills"].items() if s in L.SKILL_NAME},
            "saves": [f"save:{a}" for a in D.ABILITY_IDS if a in val["saves"]],
            "profs": list(dict.fromkeys([r["id"] for r, _f in found] + val["profs"])),
            "spells": [sp["id"] for sp in L.parse_spells(text, wrap)[0]], "lost_cards": L.read_cards(wrap)["lost"],
            "hp": val["hp"], "ac": val["ac"], "speed": val["speed"]}


def _off_limits(it):
    """Неопознанное, книги, письма и обрывки карты файл не меняет и убрать не предлагает."""
    d = it["data"]
    return bool(d.get("unid") or d.get("book") or d.get("sheet") or d.get("torn"))


def match_items(mine, theirs):
    """Вещи файла против вещей героя: [(вещь файла, [вещи героя])], [вещи героя, которых в файле нет]. Сначала — по
    названию, потом по записи справочника: «Фамильный меч» остаётся собой, даже если в LSS он «Длинный меч»."""
    left, pairs = list(mine), {}

    def take(n, test):
        hit = [i for i in left if test(i)]
        if hit:
            pairs.setdefault(n, []).extend(hit)
            left[:] = [i for i in left if i not in hit]
    for n, f in enumerate(theirs):
        k = L._key(f["name"])
        take(n, lambda i: L._key(i["name"]) == k)
    for n, f in enumerate(theirs):
        srd, mid = f["data"].get("srd"), f["data"].get("mid")       # «Длинный меч +1» — не просто «Длинный меч»
        if srd and n not in pairs:
            take(n, lambda i: (i["data"].get("srd"), i["data"].get("mid")) == (srd, mid) and not i["data"].get("unid"))
    return [(f, pairs.get(n, [])) for n, f in enumerate(theirs)], left


def armor_now(data, calc, items):
    return L._int(data.get("ac"), 0, 0, 99) or L._int(I.armor_class(items, calc)[0], 0)


# ---------- разница ----------

def class_rows(row, data, calc, new, f, state, split):
    """Строки «Уровень», «Класс», «Подкласс». Есть мультикласс — у героя или в файле — раскладка идёт одной строкой, и только
    тем, кому её можно менять (split): уровни готового героя по классам раскладывает Мастер."""
    sure = state.get("Подкласс") == "ok"
    if MC.is_multi(data) or MC.is_multi(new):
        there, here = MC.classes(new), MC.classes(data)
        count = lambda cls: {c["id"]: c["level"] for c in cls}       # noqa: E731
        if split and new["class"] and count(there) != count(here):
            row("path", "main", "Классы и уровни", MC.line(calc), MC.line(D.compute(new)), on=len(MC.full_path(new)) >= calc["level"],
                note="вместе с подклассами" if len(MC.full_path(new)) >= calc["level"] else "в файле уровень ниже")
        subs = {c["id"]: c["sub"] for c in here}
        for c in there:
            if split and c["sub"] and c["id"] in subs and c["sub"] != subs[c["id"]]:
                cls = D.CLASSES_BY_ID[c["id"]]
                names = {s["id"]: s["name"] for s in cls["subclasses"]}
                row(f"subclass:{c['id']}", "main", f"Подкласс: {cls['name'].lower()}", names.get(subs[c["id"]]), names[c["sub"]],
                    on=sure or not subs[c["id"]], note="" if sure else "похоже, но проверьте")
        return
    if f["level"] and f["level"] != calc["level"]:
        row("level", "main", "Уровень", calc["level"], f["level"], on=f["level"] > calc["level"],
            note="" if f["level"] > calc["level"] else "в файле уровень ниже")
    if new["class"] and new["class"] != data.get("class"):
        row("class", "main", "Класс", calc["class_name"], D.compute(new)["class_name"], note="вместе с подклассом")
    elif new["class"] and new["subclass"] and new["subclass"] != data.get("subclass"):
        subs = {s["id"]: s["name"] for s in D.CLASSES_BY_ID[new["class"]]["subclasses"]}
        row("subclass", "main", "Подкласс", subs.get(data.get("subclass")), subs.get(new["subclass"]),
            on=sure or not data.get("subclass"), note="" if sure else "похоже, но проверьте")


def split_note(data, new):
    """Раскладка в файле другая, а менять её может только Мастер: чем она отличается — или None."""
    if (MC.is_multi(data) or MC.is_multi(new)) and new["class"]:
        a, b = ({c["id"]: c["level"] for c in MC.classes(d)} for d in (new, data))
        if a != b:
            return "Классы и уровни", f"в файле {MC.line(D.compute(new))} — уровни готового героя по классам меняет Мастер"
    return None


def diff(name, data, items, coins, h, res, split=True):
    """Строки разницы: [{key, group, label, was, now, on, gone, note}]. gone — есть у героя, нет в файле."""
    f, new, rep = file_facts(h), res["data"], res["report"]
    calc, rows = D.compute(data), []
    state = {r["label"]: r["state"] for r in rep["rows"]}

    def row(key, group, label, was, now, on=True, gone=False, note=""):
        rows.append({"key": key, "group": group, "label": label, "was": str(was or ""), "now": str(now or ""),
                     "on": bool(on) and not gone, "gone": gone, "note": note})

    if f["name"] and _flat(f["name"]) != _flat(name):
        row("name", "main", "Имя", name, f["name"], on=False)
    class_rows(row, data, calc, new, f, state, split)
    if new["race"] and (new["race"] != data.get("race") or (new["subrace"] and new["subrace"] != data.get("subrace"))):
        sure = state.get("Раса") == "ok"
        row("race", "main", "Раса", calc["race_name"], D.compute(new)["race_name"], on=sure or not data.get("race"),
            note="" if sure else "похоже, но проверьте")
    for key, label, names in (("background", "Предыстория", D.BACKGROUNDS_BY_ID), ("alignment", "Мировоззрение", D.ALIGNMENTS_BY_ID)):
        if new[key] and new[key] != data.get(key):
            sure = state.get(label) == "ok"
            row(key, "main", label, (names.get(data.get(key)) or {}).get("name"), names[new[key]]["name"],
                on=sure or not data.get(key), note="" if sure else "похоже, но проверьте")
    if f["hp"] and f["hp"] != calc["hp"]:
        row("hp", "main", "Максимум хитов", calc["hp"], f["hp"])
    ac = armor_now(data, calc, items)
    if f["ac"] and f["ac"] != ac:
        row("ac", "main", "Класс доспеха", ac, f["ac"])
    if f["speed"] and f["speed"] != calc["speed"]:
        row("speed", "main", "Скорость", calc["speed"], f["speed"])

    have = _scores(calc)
    for a in D.ABILITY_IDS:
        if a in f["scores"] and f["scores"][a] != have[a]:
            row(f"abil:{a}", "abil", L.ABIL_NAME[a], have[a], f["scores"][a])

    marks, known = _marks(calc), P.index()
    for sid, label in L.SKILL_NAME.items():
        was, now = marks.get(sid, 0), f["skills"].get(sid, 0)
        if not f["skills"] or was == now:
            continue
        row(f"skill:{sid}", "prof", label, MARK[was], MARK[now], gone=now < was)
    owned = set(calc["proficiencies"]["owned"])
    for x in dict.fromkeys(f["profs"] + f["saves"]):
        if x not in owned and x in known:
            row(f"prof:{x}", "prof", known[x]["name"], "", "добавить")
    for key, label in (("languages", "Язык текстом"), ("proficiencies", "Владение текстом")):
        lines = {_flat(t).lower() for t in str(data.get(key) or "").splitlines()}
        for t in str(new.get(key) or "").splitlines():
            if _flat(t) and _flat(t).lower() not in lines:
                row(f"line:{key}:{_flat(t)}", "prof", label, "", t, note="в справочнике этого нет")
    for x in new.get("feats") or []:
        if x not in (data.get("feats") or []):
            row(f"feat:{x}", "prof", "Черта", "", D.FEATS_BY_ID[x]["name"])

    mine = {sp["id"] for sp in calc["spells"]} | set(data.get("spell_ids") or [])
    auto = {sp["id"] for sp in D.compute(new)["spells"]} - set(new["spell_ids"])
    level_word = lambda sp: "заговор" if not sp["level"] else f"{sp['level']} круг"   # noqa: E731
    for x in sorted(set(f["spells"]) - auto - mine, key=lambda i: (D.SPELLS_BY_ID[i]["level"], D.SPELLS_BY_ID[i]["name"])):
        row(f"spell:{x}", "spell", D.SPELLS_BY_ID[x]["name"], "", "добавить", note=level_word(D.SPELLS_BY_ID[x]))
    if f["spells"] and not f["lost_cards"]:         # есть карточки без названия — «в файле нет» сказать нельзя
        for x in data.get("spell_ids") or []:
            if x not in f["spells"] and x in D.SPELLS_BY_ID:
                row(f"spell:{x}", "spell", D.SPELLS_BY_ID[x]["name"], "", "", gone=True, note=level_word(D.SPELLS_BY_ID[x]))

    pairs, left = match_items([i for i in items if i["qty"] > 0], res["items"])
    for n, (it, hits) in enumerate(pairs):
        if not hits:
            row(f"item:{L._key(it['name'])}", "item", it["name"], "", f"добавить × {it['qty']}" if it["qty"] > 1 else "добавить",
                note="" if it["catalog"] else "своя вещь, в справочнике её нет")
        elif not any(_off_limits(i) for i in hits) and sum(i["qty"] for i in hits) != it["qty"]:
            row(f"qty:{hits[0]['id']}", "item", hits[0]["name"], sum(i["qty"] for i in hits), it["qty"])
    if res["items"]:
        for i in left:
            if not _off_limits(i) and not (i["data"].get("cursed") and i["data"].get("attuned")):
                row(f"gone:{i['id']}", "item", i["name"], f"× {i['qty']}" if i["qty"] > 1 else "", "", gone=True)
    if any(res["coins"].values()) and any(L._int(coins.get(c), 0) != res["coins"][c] for c, _ in L.COINS):
        row("coins", "item", "Монеты", coins_text(coins), coins_text(res["coins"]))

    for path, label in TEXTS:
        was, now = _get(data, path), _get(new, path)
        if _flat(now) and _flat(now) != _flat(was):
            safe = _flat(was) in _flat(now)
            row(f"text:{path}", "text", label, was, now, on=safe, note="" if safe else "заменит написанное на сайте")
    return rows


def coins_text(c):
    return ", ".join(f"{c[k]} {label}" for k, label in L.COINS if c.get(k)) or "пусто"


def stray(res):
    """Чего сайт не узнал и потому не сравнил: [(вид, текст)]."""
    rep = res["report"]
    return [("Раса" if u["kind"] == "race" else "Предыстория", f"«{u['name']}» — такой на сайте нет") for u in rep["unknown"]
            if u["kind"] in ("race", "background") and not u.get("guess")] + [m for m in rep["missing"] if m[0] not in ("Имя", "Владения", "Характеристики")]


# ---------- применение ----------

def _drop_prof(data, ident):
    """Убрать владение у героя: своё — из выборов, положенное расой или классом — «убрано у этого героя»."""
    data["proficiency_ids"] = [x for x in data.get("proficiency_ids") or [] if x != ident]
    data["proficiency_choices"] = {k: [x for x in v if x != ident] for k, v in (data.get("proficiency_choices") or {}).items()}
    if ident.startswith("skill:"):
        for key in ("skills", "expertise", "proficiency_skills_snapshot"):
            if key in data:
                data[key] = [s for s in data[key] if s != ident[6:]]
        data["choices"] = {k: [x for x in v if x != ident[6:]] if (L.class_options.OPTIONS.get(k) or {}).get("type") == "skill" else v
                           for k, v in (data.get("choices") or {}).items()}
    if ident in P.resolve(data)["fixed"]:
        data["proficiency_removed"] = sorted({*(data.get("proficiency_removed") or []), ident})


def apply_sheet(data, items, h, res, rows, picked, clean):
    """Лист героя с отмеченными строками. rows — вся разница, picked — ключи отмеченных."""
    f, new, shown = file_facts(h), res["data"], {r["key"] for r in rows}
    gone = {r["key"] for r in rows if r["gone"]}
    out = copy.deepcopy(data)
    base_calc = D.compute(data)
    if "level" in picked:
        out["level"] = f["level"]
    if "path" in picked:
        went = MC.repath(MC.full_path(data), MC.full_path(new))
        subs = {c["id"]: c["sub"] for c in MC.classes(new)}
        subs.update({c["id"]: c["sub"] for c in MC.classes(data) if c["sub"] and not (f"subclass:{c['id']}" in picked and subs.get(c["id"]))})
        out.update({"class": went[0], "subclass": subs.get(went[0], ""), "level": len(went), "class_path": went, "subclasses": subs})
        if not MC.is_multi(data):       # всё прежнее — от прежнего класса
            out.update(spells_by={data["class"]: list(data.get("spell_ids") or [])} if data.get("class") else {},
                       prepared_by={data["class"]: list(data.get("prepared_ids") or [])} if data.get("class") else {})
    elif MC.is_multi(data):
        subs = dict(out.get("subclasses") or {})
        subs.update({c["id"]: c["sub"] for c in MC.classes(new) if f"subclass:{c['id']}" in picked})
        out.update(subclasses=subs, subclass=subs.get(out["class"], ""))
    if "class" in picked:
        out["class"], out["subclass"] = new["class"], new["subclass"]
    if "subclass" in picked:
        out["subclass"] = new["subclass"]
    if "race" in picked:
        for k in ("race", "subrace", "race_ability_variant", "race_ability_choices"):
            out[k] = copy.deepcopy(new.get(k))
    for k in ("background", "alignment"):
        if k in picked:
            out[k] = new[k]
    out["feats"] = list(out.get("feats") or []) + [k[5:] for k in sorted(picked) if k.startswith("feat:")]
    out = clean(out)

    # навыки и владения: убрать, затем новое — по свободным выборам, остальное — сверх них
    raised = {k[6:]: f["skills"][k[6:]] for k in picked if k.startswith("skill:") and k not in gone}
    for k in sorted(picked & gone):
        if k.startswith("skill:"):
            if f["skills"].get(k[6:], 0):                # была компетентность, в файле — просто владение
                out["expertise"] = [s for s in out.get("expertise") or [] if s != k[6:]]
            else:
                _drop_prof(out, k)
    out = clean(out)
    calc = D.compute(out)
    owned = set(calc["proficiencies"]["owned"])
    extra = [x for x in [f"skill:{s}" for s in raised] + sorted(k[5:] for k in picked if k.startswith("prof:")) if x not in owned]
    if extra:
        out["proficiency_removed"] = [x for x in out.get("proficiency_removed") or [] if x not in extra]
        out["expertise"] = list(dict.fromkeys((out.get("expertise") or []) + [s for s, v in raised.items() if v == 2]))
        shared, sub_skills, rest = L._share(extra, out, calc)
        chosen = {c["id"]: list(c.get("selected") or []) for c in P.resolve(out)["choices"]}
        out["proficiency_choices"] = {**(out.get("proficiency_choices") or {}),
                                      **{k: chosen.get(k, []) + v for k, v in shared.items()}}
        out["choices"] = {**(out.get("choices") or {}), **{k: list(dict.fromkeys(((out.get("choices") or {}).get(k) or []) + v))
                                                         for k, v in sub_skills.items()}}
        out["proficiency_ids"] = list(dict.fromkeys(list(out.get("proficiency_ids") or []) + rest))
    now = _marks(D.compute(clean(out)))
    out["expertise"] = list(dict.fromkeys((out.get("expertise") or []) + [s for s, v in raised.items() if v == 2 and now.get(s) != 2]))
    for k in (r["key"] for r in rows if r["key"] in picked and r["key"].startswith("line:")):
        _line, key, text = k.split(":", 2)
        out[key] = "\n".join(x for x in (str(out.get(key) or "").rstrip(), text) if x)

    drop = {k[6:] for k in picked & gone if k.startswith("spell:")}
    add = [k[6:] for k in (r["key"] for r in rows) if k in picked and k.startswith("spell:") and k not in gone]
    out["spell_ids"] = [x for x in out.get("spell_ids") or [] if x not in drop] + add
    out["prepared_ids"] = [x for x in out.get("prepared_ids") or [] if x not in drop]
    for path, _label in TEXTS:
        if f"text:{path}" in picked:
            _put(out, path, _get(new, path))
    out = clean(out)

    # итог характеристик — как в файле: у отмеченных и у тех, что совпадали и сдвинулись бы от новой расы или черты
    before = _scores(base_calc)
    aim = {a: f["scores"][a] if f"abil:{a}" in picked else before[a] if f"abil:{a}" not in shown and a in f["scores"] else None
           for a in D.ABILITY_IDS}
    for _ in range(2):
        have = _scores(D.compute(out))
        for a, want in aim.items():
            if want is not None and want != have[a]:
                part = "abilities_base" if "race" in picked else "abilities_extra"
                out[part] = dict(out[part], **{a: out[part].get(a, 0) + want - have[a]})
        out = clean(out)

    # хиты, КД, скорость: своё число — только если сайт по правилам считает иначе
    calc = D.compute(out)
    if f["hp"] and ("hp" in picked or ("hp" not in shown and calc["hp"] != f["hp"])):
        out["hp_max"] = "" if calc.get("hp_auto") == f["hp"] else str(f["hp"])
    if "ac" in picked:
        out["ac"] = "" if L._int(I.armor_class(items, calc)[0], 0) == f["ac"] else str(f["ac"])
    if "speed" in picked:
        own = {k: v for k, v in (out.get("own_nums") or {}).items() if k != "speed"}
        auto = D.compute(clean(dict(out, own_nums=own)))["speed"]
        out["own_nums"] = own if auto == f["speed"] else dict(own, speed=f["speed"])
    return clean(passed_levels.adopt(out, data))


def item_plan(items, res, picked):
    """Что сделать с вещами: ([новая вещь], [(id, было, стало)], [id убрать])."""
    pairs, left = match_items([i for i in items if i["qty"] > 0], res["items"])
    add, qty = [], []
    for it, hits in pairs:
        if not hits:
            if f"item:{L._key(it['name'])}" in picked:
                add.append(it)
        elif f"qty:{hits[0]['id']}" in picked:
            delta = it["qty"] - sum(i["qty"] for i in hits)
            for i in hits:                    # одна вещь в нескольких строках: прибавляем к первой, убавляем по очереди
                step = delta if delta > 0 else max(delta, -i["qty"])
                if step:
                    qty.append((i["id"], i["qty"], i["qty"] + step))
                    delta -= step
    return add, qty, [i["id"] for i in left if f"gone:{i['id']}" in picked]


def stamp(name, data, items, coins):
    """Отпечаток героя: пока выбирали строки, лист могли изменить."""
    raw = json.dumps([name, data, [[i["id"], i["name"], i["qty"], i["data"]] for i in items], coins], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


# ---------- страницы ----------

def install(a):
    app = a.app

    def hero_of(cid):
        ch = a.get_character(cid)
        if not a.can_edit(ch):
            abort(403)
        return ch

    def page(ch, **kw):
        return render_template("lss_update.html", ch=ch, rk=secrets.token_hex(12), **kw)

    def compare(ch, hero):
        rules = a.campaign_rules(ch["campaign_id"])
        res = L.build(hero, a.clean_character_data, rules["methods"], rules["pb_total"])
        split = a.can_class_path(ch, rules)
        # умения, варианты и свои строки, которые сайт сам записал в файл (turntables/lss_skills.py), — не новость
        mine = [r["name"] for g in a.lss_skills.groups(ch, a.class_passport(ch)) for r in g["rows"]]
        own = a.lss_skills.load_picks(a.get_db(), ch["id"])["own"].split("\n")
        for src in (ch["calc"].get("race"), ch["calc"].get("subrace")):         # полный текст особенностей расы — на второй странице файла
            own += [p for t in (src or {}).get("traits") or [] for p in str(t[1]).split("\n")]
        res["data"]["features"] = L.drop_known(res["data"].get("features"), mine + ["Дал Мастер", "Убрано у этого героя"], own)
        items, coins = a.load_items(ch["id"]), a.load_char_state(ch["id"]).get("coins") or {}
        data = a.clean_character_data(ch["data"])
        rows = diff(ch["name"], data, items, coins, hero, res, split)
        if hero_lock.locked(ch):              # уровни согласованного героя растут только через «Повышение»
            rows = [r for r in rows if r["key"] not in ("level", "path")]
        res["split_note"] = None if split else split_note(data, res["data"])
        return res, items, coins, data, rows

    def show(ch, payload, cmp, picked=None, **kw):
        res, items, coins, data, rows = cmp
        for r in rows:
            r["on"] = r["on"] if picked is None else r["key"] in picked
        groups = [(title, [r for r in rows if r["group"] == g and not r["gone"]]) for g, title in GROUPS]
        return page(ch, step="diff", res=res, payload=payload, seen=stamp(ch["name"], data, items, coins), total=len(rows),
                    groups=[(t, r) for t, r in groups if r], gone=[r for r in rows if r["gone"]],
                    stray=stray(res) + ([res["split_note"]] if res["split_note"] else []),
                    other_name=any(r["key"] == "name" for r in rows), **kw)

    def refused(ch, data):
        """Почему игроку нельзя сохранить такой лист — те же запреты, что в редакторе."""
        if a.is_admin():
            return ""
        db, uid, cid = a.get_db(), a.current_user()["id"], ch["campaign_id"]
        camp, rules = db.execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone(), a.campaign_rules(cid)
        no = (camp and a.zero_hero_refusal(camp, uid, data, False)) \
            or book_rules.refusal(rules, data, ch["data"], False, a.zero_lock(cid, uid)) or a.class_path_refusal(ch, data, rules)
        if not no and not rules["variant_feat"] and not a.rulings_mod.applies(ch) and len(data["feats"]) > len(ch["data"].get("feats", [])):
            no = a.extra_feats_problem(data, cid)
        return no or ""

    @app.route("/character/<int:cid>/update-lss", methods=["GET", "POST"])
    @a.login_required
    def character_update_lss(cid):
        ch = hero_of(cid)
        if request.method == "GET":
            return page(ch, step="file")
        up, raw = request.files.get("file"), None
        if up and up.filename:
            raw = up.stream.read(L.MAX_BYTES + 1)
            if len(raw) > L.MAX_BYTES:
                return page(ch, step="file", error=f"Файл слишком большой: больше {L.MAX_BYTES // (1024 * 1024)} МБ.")
        elif request.form.get("payload"):
            raw = request.form["payload"]
            if len(raw) > L.MAX_BYTES * 2:
                abort(413)
        if raw is None:
            return page(ch, step="file", error="Выберите файл, который LSS отдаёт по «Скачать .json».")
        try:
            heroes = L.read_file(raw)
        except ValueError as e:
            return page(ch, step="file", error=str(e))
        pick = request.form.get("pick", "")
        lines = [L.hero_line(h) for h in heroes]
        if len(heroes) > 1 and not pick.isdigit():
            same = [i for i, x in enumerate(lines) if L._key(x["name"]) == L._key(ch["name"])]
            first = same[0] if same else next((i for i, x in enumerate(lines) if not x["empty"]), 0)
            whole = raw.decode("utf-8-sig", "replace") if isinstance(raw, bytes) else raw
            return page(ch, step="pick", heroes=lines, first=first, payload=whole)
        hero = heroes[min(int(pick or 0), len(heroes) - 1)]
        return show(ch, json.dumps({**hero["wrap"], "data": hero["data"]}, ensure_ascii=False), compare(ch, hero))

    @app.route("/character/<int:cid>/update-lss/apply", methods=["POST"])
    @a.login_required
    def character_update_lss_apply(cid):
        ch, raw = hero_of(cid), request.form.get("payload", "")
        if len(raw) > L.MAX_BYTES * 2:
            abort(413)
        try:
            hero = L.read_file(raw)[0]
        except ValueError as e:
            flash(str(e), "error")
            return redirect(url_for("character_update_lss", cid=cid))
        cmp = compare(ch, hero)
        res, items, coins, old, rows = cmp
        picked = set(request.form.getlist("take")) & {r["key"] for r in rows}
        if request.form.get("seen") != stamp(ch["name"], old, items, coins):
            return show(ch, raw, cmp, picked, error="Пока вы выбирали, героя изменили. Разница пересчитана — проверьте отмеченное."), 409
        if not picked:
            return show(ch, raw, cmp, picked, error="Ничего не отмечено — выберите, что принять из файла."), 400
        data = apply_sheet(old, items, hero, res, rows, picked, a.clean_character_data)
        name = res["name"] if "name" in picked else ch["name"]
        sheet = data != old or name != ch["name"]
        no = refused(ch, data) if sheet else ""
        if no:
            return show(ch, raw, cmp, picked, error=no), 400
        problems = a.rulings_mod.new_problems(ch, data, ch["campaign_id"]) if sheet else []
        if problems and not request.form.get("rules_ack"):
            return show(ch, raw, cmp, picked, warn=problems)
        hold = bool(problems) and a.rulings_mod.mode_for(ch["campaign_id"]) == "b"

        db, ts, uid = a.get_db(), a.now(), a.current_user()["id"]
        add, qty, gone = item_plan(items, res, picked)
        if hero_lock.locked(ch):              # согласованный герой: всё из файла — просьба Мастеру
            rows, had = {i["id"]: i for i in items}, a.load_char_state(cid).get("coins") or {}
            ops = [{"op": "add", "name": it["name"], "kind": it["kind"], "qty": it["qty"], "weight": it["weight"],
                    "data": dict(it["data"], equipped=False, attuned=False)} for it in add]
            for op in ops:
                if op["data"].get("srd"):
                    op["data"]["proficient"] = I.proficient_with(op["data"]["srd"], ch["calc"])
            for iid, was, now in qty:
                row = {k: rows[iid][k] for k in ("name", "kind", "qty", "weight", "data")}
                ops.append({"op": "edit", "iid": iid, "was": dict(row, qty=was), "now": dict(row, qty=now)})
            ops += [{"op": "delete", "iid": iid, "name": rows[iid]["name"]} for iid in gone]
            if "coins" in picked:
                delta = {k: v - (had.get(k) or 0) for k, v in res["coins"].items() if v != (had.get(k) or 0)}
                ops += [{"op": "coins", "delta": delta}] if delta else []
            said = hero_lock.sheet(ch, data, name, "Обновление из LSS", problems) if sheet else "same"
            if ops:
                hero_lock.ask(ch, ops)
            db.commit()
            flash("Отправлено Мастеру. На листе это появится, когда он примет." if ops or said == "sent" else "Новое из файла — только ваши заметки: они сохранены."
                  if said == "free" else "В файле нет ничего нового.", "ok")
            return redirect(url_for("character_view", cid=cid) + "#rulings")
        if add or qty or gone or "coins" in picked:
            snap, said = a.Snapshot().char(cid), []
            calc, names = D.compute(data), {i["id"]: i["name"] for i in items}
            sort = max([i["sort"] or 0 for i in items], default=0)
            for n, it in enumerate(add, 1):
                idata = dict(it["data"], equipped=False, attuned=False)      # надевают и настраиваются в листе
                if idata.get("srd"):
                    idata["proficient"] = I.proficient_with(idata["srd"], calc)
                iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                                 " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                                 (cid, it["name"], it["kind"], it["qty"], it["weight"], json.dumps(idata, ensure_ascii=False), sort + n, ts)).lastrowid
                snap._add(f"item:{iid}", None)
                said.append(f"+ «{it['name']}»" + (f" ×{it['qty']}" if it["qty"] > 1 else ""))
            for iid, was, now in qty:
                snap.item(iid)
                db.execute("UPDATE items SET qty = ? WHERE id = ?", (now, iid))
                said.append(f"«{names[iid]}» {was} → {now}")
            for iid in gone:
                snap.item(iid)
                db.execute("DELETE FROM items WHERE id = ?", (iid,))
                said.append(f"− «{names[iid]}»")
            st = a.load_char_state(cid)
            if "coins" in picked:
                st["coins"] = {**(st.get("coins") or {}), **res["coins"]}
                said.append(f"монеты: {coins_text(res['coins'])}")
            a.save_char_state(cid, st)
            a.item_log(ch, "обновлено из файла LSS: " + ", ".join(said), snap)
        if sheet and hold:
            a.rulings_mod.submit(ch, problems, "sheet", "Обновление из LSS", "b", ch["data"], data, ch["name"], name)
        elif sheet:
            blob = json.dumps(data, ensure_ascii=False)
            db.execute("UPDATE characters SET name = ?, data = ?, updated_at = ?, updated_by = ? WHERE id = ?", (name, blob, ts, uid, cid))
            if not a.is_admin() and ch["approval"] == "pending":      # правка после отправки — отправить заново
                db.execute("UPDATE characters SET approval = 'draft' WHERE id = ?", (cid,))
            if a.is_admin():
                a.zero_master_saved(ch["campaign_id"], ch["owner_id"], data)
                a.own_allow(db, cid, ch["campaign_id"], data)
            a.notify_owner(ch, f"{name}: лист обновлён из файла LSS", url_for("character_view", cid=cid))
            a.add_character_revision(db, cid, name, ch["campaign_id"], ch["owner_id"], blob, "Обновлён из Long Story Short")
            if problems:
                a.rulings_mod.submit(ch, problems, "sheet", "Обновление из LSS", "a", ch["data"], data, ch["name"], name)
        db.commit()
        flash(f"{name}: принято из файла LSS — {len(picked)}." + (
            " Изменения листа ждут решения Мастера: появятся, когда он их примет." if hold else
            " Всё, что не по правилам, ушло Мастеру на решение." if problems else ""), "ok")
        return redirect(url_for("character_view", cid=cid))
