"""«Дать или убрать» у одного героя: сопротивление, заклинание расы, боевой стиль (решение Мастера, 21.12.2026).

Раса, класс и другие герои не меняются — в листе лежат два списка ключей:
  hero_removed — что убрано: "resist:огонь", "spell:darkness" (заклинание расы вместе со счётчиком), "style" (место боевого
      стиля). Убирать может и игрок: появляется пункт «не по правилам», решает Мастер (turntables/rulings.py).
  hero_given — что дал Мастер: "resist:холод", "spell:misty-step:cha" (раз за долгий отдых, без ячейки; последняя часть —
      характеристика для Сл и атаки), "style" (ещё одно место). Игрок этот список не меняет: при сохранении листа берётся
      тот, что уже в базе.
  hero_removed_gm — что из убранного убрал сам Мастер. Вернул это игрок — «Возвращено убранное Мастером: …» уходит Мастеру
      на решение (решение Мастера, 22.12.2026). Своё убранное игрок возвращает без вопроса. Список игрок тоже не меняет.
  proficiency_removed_gm — то же для владений и языков (само «убрано» — proficiency_removed, turntables/proficiencies.py).
Расчёт — крючки в dnd_data.compute, class_spells и resource_presets; остальное ставит install()."""
import json

from flask import has_request_context, request

from turntables import class_options
from turntables import classes_data
from turntables import multiclass
from turntables import proficiencies

REMOVED, GIVEN, LOCKED = "hero_removed", "hero_given", "hero_removed_gm"
GIFT = "дар Мастера"                       # откуда — в листе, в выборах и у заклинания
COUNTER = "Дар Мастера: "                  # счётчик данного заклинания
STYLE = "style"
CASTING = ("int", "wis", "cha")
PROBLEM = "Убрано у этого героя: "
RETURNED = "Возвращено убранное Мастером: "
P_REMOVED, P_LOCKED = "proficiency_removed", "proficiency_removed_gm"
P_RETURNED = "Возвращены владения и языки, убранные Мастером: "
# что убрал сам Мастер → (что убрано вообще, пункт о возврате, раздел редактора)
LOCKS = {LOCKED: (REMOVED, RETURNED, "gifts"), P_LOCKED: (P_REMOVED, P_RETURNED, "prof")}
LIMIT = 30
# счётчики рас, названные не по заклинанию: ключ → заклинания, ради которых он есть
RES_SPELLS = {"firbolg_magic": ("Detect Magic", "Disguise Self"), "chicken_run": ("Polymorph",), "mouse_familiar": ("Find Familiar",)}
# заклинания рас, от которых на сайте только счётчик
RES_ONLY = ("wall_of_water",)
# «сопротивление …» — дательный падеж названий видов урона
TO = {"рубящий": "рубящему урону", "колющий": "колющему урону", "дробящий": "дробящему урону", "огонь": "огню", "холод": "холоду",
      "электричество": "электричеству", "звук": "звуку", "кислота": "кислоте", "яд": "яду", "некротический": "некротическому урону",
      "излучение": "излучению", "силовое поле": "силовому полю", "психический": "психическому урону"}


def _D():
    from turntables import dnd_data
    return dnd_data


def _keys(v):
    return list(dict.fromkeys(x for x in (v if isinstance(v, list) else []) if isinstance(x, str)))[:LIMIT]


def resist_text(name):
    return "сопротивление " + TO.get(name, name)


def _serves(res, sp):
    """Счётчик расы res — для заклинания sp: по названию («Магия дроу: тьма») или по RES_SPELLS."""
    return sp["name"].lower() in res[1].lower() or sp["en"] in RES_SPELLS.get(res[0], ())


def racial(race, sub):
    """Что можно убрать у расы и подрасы: [{"id", "kind", "name", "src", "lvl", "res": [ключи счётчиков]}]."""
    D = _D()
    srcs = [s for s in (race, sub) if s]
    counters = [r for s in srcs for r in s.get("res") or []]
    out = {}

    def add(kind, ident, name, src, lvl=1, res=()):
        out.setdefault(f"{kind}:{ident}", {"id": f"{kind}:{ident}", "kind": kind, "name": name, "src": src["name"], "lvl": lvl, "res": list(res)})
    by_name = {}
    for src in srcs:
        for r in src.get("resist") or []:
            add("resist", r, r, src)
        for lv, names in sorted((src.get("innate") or {}).items(), key=lambda x: int(x[0])):
            for sp in filter(None, map(D.spell_by_en, names)):
                add("spell", sp["id"], sp["name"], src, int(lv), [r[0] for r in counters if _serves(r, sp)])
        for p in src.get("picks") or []:            # «Заговор высшего эльфа» — заклинание расы на выбор
            spec = class_options.OPTIONS.get(p["set"]) or {}
            if spec.get("type") == "spell":
                add("spell", p["set"], spec["name"], src, p.get("lvl") or 1)
    used = {k for x in out.values() for k in x["res"]}
    for src in srcs:                                # заклинание, которое у расы записано одним счётчиком
        for key, name, _mx, _reset, *since in src.get("res") or []:
            if key not in used:
                by_name = by_name or {s["name"].lower() for s in D.SPELLS}
                if key in RES_ONLY or name.lower() in by_name:
                    add("spell", key, name, src, since[0] if since else 1, [key])
    return list(out.values())


def removed(data, race, sub, key=REMOVED):
    """Ключи убранного, которые у этой расы и класса есть (сменили расу — старое не действует)."""
    cut = set(_keys(data.get(key)))
    if not cut:
        return cut
    can = {x["id"] for x in racial(race, sub)}
    if STYLE in cut and any(is_style(f) for c in multiclass.classes(data) if c["id"] in _D().CLASSES_BY_ID
                            for f in classes_data.features_up_to(c["id"], c["sub"], 20)):
        can.add(STYLE)
    return cut & can


def strip(race, sub, cut):
    """Раса и подраса без убранного — для умений, дающих сопротивления, заклинания и выборы (сами записи не меняются)."""
    if not cut:
        return race, sub
    D = _D()

    def one(src):
        if not src:
            return src
        gone = lambda en: f"spell:{(D.spell_by_en(en) or {}).get('id')}" in cut   # noqa: E731
        out = dict(src, resist=[r for r in src.get("resist") or [] if f"resist:{r}" not in cut],
                   picks=[p for p in src.get("picks") or [] if f"spell:{p['set']}" not in cut])
        if src.get("innate"):
            out["innate"] = {k: [en for en in v if not gone(en)] for k, v in src["innate"].items()}
        return out
    return one(race), one(sub)


def is_style(row):
    """Умение класса «Боевой стиль» (и второй стиль чемпиона) — строка classes_data.features_up_to."""
    meta = row[3] if len(row) > 3 and isinstance(row[3], dict) else {}
    return any(p.get("set") == "fstyle" for p in meta.get("picks") or [])


def class_rows(rows, cut):
    return [r for r in rows if not is_style(r)] if STYLE in cut else rows


def given(data):
    """Данное Мастером, разобранное: [{"id", "kind", "name", "ab"}] — без незнакомого и повторов."""
    D, out, seen = _D(), [], set()
    for ident in _keys(data.get(GIVEN)):
        kind, _, rest = ident.partition(":")
        ab = ""
        if kind == "resist" and rest in TO:
            name = rest
        elif kind == "spell":
            rest, _, ab = rest.rpartition(":")
            if ab not in CASTING or rest not in D.SPELLS_BY_ID:
                continue
            name = D.SPELLS_BY_ID[rest]["name"]
        elif ident == STYLE:
            name = "боевой стиль"
        else:
            continue
        if (kind, rest) not in seen:
            seen.add((kind, rest))
            out.append({"id": ident, "kind": kind, "name": name, "ab": ab, "ref": rest})
    return out


def res_key(sid):
    return "gift_" + sid


def rows(data):
    """Данное Мастером — строкой умения для class_options.gather."""
    got = given(data)
    if not got:
        return []
    fx, D = {}, _D()
    resist = [f"{x['name']} ({GIFT})" for x in got if x["kind"] == "resist"]
    if resist:
        fx["resist"] = resist
    res = [(res_key(x["ref"]), COUNTER + x["name"], 1, "long") for x in got
           if x["kind"] == "spell" and D.SPELLS_BY_ID[x["ref"]]["level"] > 0]
    if res:
        fx["res"] = res
    every = [i["id"] for i in class_options.OPTIONS["fstyle"]["items"]]
    return [(1, GIFT, "", {"picks": [class_options.P("fstyle", 1, only=every)] if any(x["kind"] == STYLE for x in got) else [], "fx": fx}, False)]


def spells(data):
    """[(заклинание, запись способа для dnd_data.cast_way)] — раз за долгий отдых без ячейки, заговор — по желанию."""
    D = _D()
    return [(D.SPELLS_BY_ID[x["ref"]], "free" if D.SPELLS_BY_ID[x["ref"]]["level"] == 0 else {"res": res_key(x["ref"]), "n": 1})
            for x in given(data) if x["kind"] == "spell"]


def _text(kind, name):
    return resist_text(name) if kind == "resist" else f"«{name}»" if kind == "spell" else name


def sheet(data, race, sub, cut):
    """Для листа и подсказок: calc["gifts"]."""
    def named(ids):
        out = [dict(x, text=_text(x["kind"], x["name"])) for x in racial(race, sub) if x["id"] in ids] if ids else []
        return out + ([{"id": STYLE, "kind": STYLE, "name": "боевой стиль", "text": "боевой стиль", "src": "класс", "lvl": 1, "res": []}]
                      if STYLE in ids else [])
    gone = named(cut)
    left = {k for x in racial(race, sub) if x["id"] not in cut for k in x["res"]} if cut else set()   # счётчик на два заклинания
    return {"removed": gone, "returned": named(removed(data, race, sub, LOCKED) - cut), "given": [dict(x, text=_text(x["kind"], x["name"])) for x in given(data)],
            "off_res": sorted({k for x in gone for k in x["res"]} - left), "style_off": STYLE in cut}


def nums(calc, sid, way=None, st=None):
    """Числа _nums, к которым прибавлено умение подкласса: «Учёный по заговорам» (turntables/spell_adds.py)."""
    out = _nums(calc, sid, way)
    from turntables import spell_adds
    plus = spell_adds.nums(calc, _D().SPELLS_BY_ID[sid], out or multiclass.spell_part(calc, sid).get("spell"), st) if spell_adds.rows(calc) and sid in _D().SPELLS_BY_ID else None
    return {k: plus[k] for k in ("ability", "dc", "attack")} if plus else out


def _nums(calc, sid, way=None):
    """Сл и атака данного Мастером или расового заклинания, если они не те, что у заклинаний класса: {"ability", "dc", "attack"}
    или None. way — выбранный способ: то же заклинание, наложенное ячейкой класса, идёт с числами класса."""
    x = next((x for x in (calc.get("gifts") or {}).get("given") or [] if x["kind"] == "spell" and x["ref"] == sid), None)
    own = multiclass.spell_part(calc, sid).get("spell")       # у мультикласса — числа класса, от которого заклинание
    same = None if own is calc.get("spell") or not own else {k: own[k] for k in ("ability", "dc", "attack")}
    if not x:
        r = (calc.get("race_spells") or {}).get(sid)         # turntables/race_spells.py
        return same if not r or own and (own["ability"] == r["ability"] or way in ("slot", "ritual") and not r.get("feat")) else dict(r)
    D = _D()
    ab = next(a for a in calc["abilities"] if a["id"] == x["ab"])
    if own and (own["ability"] == ab["name"] or way in ("slot", "ritual")):
        return same
    m = D.mod(ab["score"]) + calc["prof_n"]
    return {"ability": ab["name"], "dc": 8 + m, "attack": D.fmt_mod(m)}


def counters(calc):
    """Пояснения к счётчикам данных заклинаний: [(название счётчика, текст)] — для turntables/resource_help.py."""
    D, names = _D(), {"int": "Интеллекта", "wis": "Мудрости", "cha": "Харизмы"}
    return [(f"{COUNTER}{x['name']}", f"Заклинание «{x['name']}» раз за долгий отдых, без ячейки. Сл и атака считаются от {names[x['ab']]}.")
            for x in (calc.get("gifts") or {}).get("given") or [] if x["kind"] == "spell" and D.SPELLS_BY_ID[x["ref"]]["level"] > 0]


def client():
    """Данные раздела «Дать или убрать» редактора."""
    D = _D()
    races = {}
    for r in D.RACES:
        for s in [None] + list(r.get("subraces") or []):
            items = racial(r, s)
            if items:
                races[f"{r['id']}:{s['id'] if s else ''}"] = [{k: x[k] for k in ("id", "kind", "name", "src", "lvl")} for x in items]
    return {"races": races, "dtypes": [[k, v] for k, v in TO.items()], "gift": GIFT,
            "casting": [[a["id"], a["name"]] for a in D.ABILITIES if a["id"] in CASTING],
            "styles": [[i["id"], i["name"]] for i in class_options.OPTIONS["fstyle"]["items"]]}


def problem(calc):
    """Пункт «не по правилам»: «Убрано у этого героя: сопротивление огню, «Тьма»»."""
    rows_ = (calc.get("gifts") or {}).get("removed") or []
    return PROBLEM + ", ".join(x["text"] for x in rows_) if rows_ else ""


def _prof_name(ident):
    return (proficiencies.index().get(ident) or {"name": ident})["name"]


def returned(data, calc, lock):
    """Убрал Мастер, а у героя это снова есть: {ключ: название}."""
    if lock == LOCKED:
        return {x["id"]: x["text"] for x in calc["gifts"]["returned"]}
    return {i: _prof_name(i) for i in _keys(data.get(lock)) if i in calc["proficiencies"]["owned"]}


def returned_problem(data, calc, lock):
    """Пункт «не по правилам»: «Возвращено убранное Мастером: …», «Возвращены владения и языки, убранные Мастером: …»."""
    back = returned(data, calc, lock)
    return LOCKS[lock][1] + ", ".join(back.values()) if back else ""


def locked_after(db, cid, prev, cut, lock):
    """Мастер сохранил лист: что теперь убрано им. Новое убранное — его; возвращённое игроком он принял, раз сохранил, —
    кроме того, что ещё ждёт решения в «На решение»."""
    was, old = set(_keys(prev.get(lock))), set(_keys(prev.get(LOCKS[lock][0])))
    out = (was & cut) | (cut - old)
    if was - old - cut and db.execute("SELECT 1 FROM rulings WHERE character_id = ? AND status = 'pending' AND items LIKE ?",
                                      (cid, f"%{LOCKS[lock][1]}%")).fetchone():
        out |= was - old - cut
    return out


def settle(db, cid, blob):
    """Мастер разрешил вернуть своё убранное: дальше это обычное умение по правилам, разрешение больше не нужно."""
    for lock, (_, head, _) in LOCKS.items():
        asked = db.execute("SELECT id, text FROM rule_allowances WHERE character_id = ? AND text LIKE ?", (cid, head + "%")).fetchall()
        row = db.execute("SELECT data FROM characters WHERE id = ?", (cid,)).fetchone() if asked else None
        if not row:
            continue
        data, copy = json.loads(row["data"] or "{}"), json.loads(blob)
        done = {i for i, name in returned(data, _D().compute(data), lock).items()
                if any(f", {name}," in f", {r['text'][len(head):]}," for r in asked)}
        if not done:
            continue
        for d in (data, copy):
            d[lock] = [i for i in _keys(d.get(lock)) if i not in done]
            if not d[lock]:
                del d[lock]
        db.execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), cid))
        db.executemany("DELETE FROM rule_allowances WHERE id = ?", [(r["id"],) for r in asked])
        blob = json.dumps(copy, ensure_ascii=False)
    return blob


def _name(ident):
    """Ключ → слова для «было → стало» в решениях Мастера."""
    kind, _, rest = ident.partition(":")
    if kind == "resist":
        return resist_text(rest)
    if kind == "spell":
        D = _D()
        sid = rest.rpartition(":")[0] if rest.rpartition(":")[2] in CASTING else rest
        return "«" + (D.SPELLS_BY_ID.get(sid) or class_options.OPTIONS.get(sid) or {"name": sid})["name"] + "»"
    return "боевой стиль"


def install(a):
    from turntables import rulings
    app, D = a.app, a.dnd_data
    app.jinja_env.globals["hero_gifts_client"] = client
    app.jinja_env.globals["gift_nums"] = nums
    rulings.LABELS.update({REMOVED: "Убрано у героя", GIVEN: "Дал Мастер"})
    rulings.QUIET.update(LOCKS)
    base_name = rulings._name
    rulings._name = lambda key, x: _name(x) if key in (REMOVED, GIVEN) and isinstance(x, str) else base_name(key, x)

    # ---- хранение: игрок меняет только «убрано»; «дано» и «убрал Мастер» берутся из базы
    base_clean = a.clean_character_data

    def clean(raw):
        out = base_clean(raw)
        raw = raw if isinstance(raw, dict) else {}
        race = D.RACES_BY_ID.get(out.get("race"))
        sub = next((s for s in (race or {}).get("subraces", []) if s["id"] == out.get("subrace")), None)
        cut = removed(raw, race, sub)
        gifts, locked = raw, {k: _keys(raw.get(k)) for k in LOCKS}
        if has_request_context() and request.endpoint in ("character_edit", "rules_check", "character_import_lss_create"):
            db, cid = a.get_db(), (request.view_args or {}).get("cid") or 0
            row = db.execute("SELECT data FROM characters WHERE id = ?", (cid,)).fetchone()
            prev = json.loads(row["data"] or "{}") if row else {}
            if a.is_admin():
                locked = {k: locked_after(db, cid, prev, now_, k) for k, now_ in ((LOCKED, cut), (P_LOCKED, set(out.get(P_REMOVED) or [])))}
            else:
                gifts, locked = prev, {k: _keys(prev.get(k)) for k in LOCKS}
        got = [x["id"] for x in given(gifts)]
        if cut:
            out[REMOVED] = sorted(cut)
        out.update({k: sorted(v) for k, v in locked.items() if v})
        if got:
            out[GIVEN] = got
        return out

    a.clean_character_data = clean

    # ---- «не по правилам»: убрал игрок или вернул убранное Мастером — решает Мастер, убрал Мастер — уже решено
    base_problems, base_allow = a.character_problems, a.own_allow

    def problems(ch):
        texts = [(problem(ch["calc"]), "gifts")] + [(returned_problem(ch["data"], ch["calc"], k), sec) for k, (_, _, sec) in LOCKS.items()]
        return base_problems(ch) + [{"level": "warn", "text": t, "sec": sec} for t, sec in texts if t]

    def allow(db, cid, campaign_id, data):
        base_allow(db, cid, campaign_id, data)
        for _, head, _ in LOCKS.values():
            db.execute("DELETE FROM rule_allowances WHERE character_id = ? AND text LIKE ?", (cid, head + "%"))
        # и то, что игрок вернул, а Мастер ещё не решил: отклонит — оно снова убрано, и это его решение
        both = lambda lock: list(dict.fromkeys(_keys(data.get(LOCKS[lock][0])) + _keys(data.get(lock))))   # noqa: E731
        for head, text in ((PROBLEM, problem(D.compute(dict(data, **{REMOVED: both(LOCKED)})))),
                           (a.REMOVED_PROBLEM, a.REMOVED_PROBLEM + ", ".join(map(_prof_name, both(P_LOCKED))) if both(P_LOCKED) else "")):
            db.execute("DELETE FROM rule_allowances WHERE character_id = ? AND ruling_id IS NULL AND text LIKE ?", (cid, head + "%"))
            if not text:
                continue
            db.execute("INSERT OR REPLACE INTO rule_allowances (character_id, campaign_id, text, ruling_id, created_at, created_by, once)"
                       " VALUES (?, ?, ?, NULL, ?, ?, 0)", (cid, campaign_id, text, a.now(), a.current_user()["id"]))

    a.character_problems, a.own_allow = problems, allow

    # ---- лист изменился: счётчики убранного и забранного уходят из трекера
    base_revision = a.add_character_revision

    def revision(db, cid, name, campaign_id, owner_id, blob, note=""):
        blob = settle(db, cid, blob)
        base_revision(db, cid, name, campaign_id, owner_id, blob, note)
        row = db.execute("SELECT data FROM character_state WHERE character_id = ?", (cid,)).fetchone()
        if not row:
            return
        st = json.loads(row["data"] or "{}")
        have = [r for r in st.get("resources") or [] if isinstance(r, dict)]
        calc = D.compute(json.loads(blob))
        off = set(calc["gifts"]["off_res"]) | ({r.get("key") for r in have if str(r.get("key") or "").startswith("gift_")}
                                              - {res_key(x["ref"]) for x in calc["gifts"]["given"] if x["kind"] == "spell"})
        keep = [r for r in have if r.get("key") not in off]
        if len(keep) != len(have):
            st["resources"] = keep
            db.execute("UPDATE character_state SET data = ? WHERE character_id = ?", (json.dumps(st, ensure_ascii=False), cid))

    a.add_character_revision = revision

    # ---- стиль убран: умения «Боевой стиль» нет ни в листе, ни в повышении уровня
    base_passport, base_plan = a.class_passport, a.levelup_plan

    def passport(ch):
        pp = base_passport(ch)
        if pp and ch["calc"]["gifts"]["style_off"]:
            keep = [not is_style(f) for f in pp["features"]]
            pp["feature_cards"] = [c for c, k in zip(pp["feature_cards"], keep) if k]
            pp["features"] = [f for f, k in zip(pp["features"], keep) if k]
        return pp

    def plan(ch):
        p = base_plan(ch)
        if ch["calc"]["gifts"]["style_off"]:
            p["features"] = [f for f in p["features"] if not is_style(f)]
        return p

    a.class_passport, a.levelup_plan = passport, plan
