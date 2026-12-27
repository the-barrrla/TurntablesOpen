"""Дары героев: чары, благословения и эпические дары — награда, которую нельзя продать или украсть.

Правда — в таблице boons, а не в листе героя: лист, его версии, LSS и замок согласованного героя о дарах не знают.
app.character_info кладёт действующие дары в data["boons"] (load), и dnd_data.compute считает их строкой умения (rows) и
числами, которых у умений не бывает (nums). Что дар действует, нигде не записано, а выводится: выдан, срок не вышел по часам
мира, применения чар не кончились. Поэтому «Отменить» возвращает всё ровно назад само.
Счётчик применений — обычный ресурс героя с ключом boon_<id>. Заготовка (status draft) игрокам и телевизору не видна нигде.
Правила даров — turntables/boons_data.py. Страницы — templates/boons.html, _boons_hero.html, static/boons.js.
"""
import json
import re
import time
from types import SimpleNamespace

from flask import abort, g, render_template, request, url_for

from turntables import boon_band, boons_data as B

DAY = 1440
WEEK = 7 * DAY
TV_HOLD = 14
GROUP = "Дары"
TAG = "boon:"
SWORDS = {"greatsword", "longsword", "shortsword", "scimitar", "rapier", "double-bladed-scimitar"}
SLAYERS = {"dragon": ("dragon-slayer", "драконы"), "giant": ("giant-slayer", "великаны")}
SCHEMA = """
CREATE TABLE IF NOT EXISTS boons (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER REFERENCES characters(id) ON DELETE CASCADE,
    heroes       TEXT NOT NULL DEFAULT '[]',
    status       TEXT NOT NULL DEFAULT 'draft',
    bkey         TEXT NOT NULL,
    spec         TEXT NOT NULL DEFAULT '{}',
    giver_kind   TEXT NOT NULL DEFAULT 'god',
    giver        TEXT NOT NULL DEFAULT '',
    why          TEXT NOT NULL DEFAULT '',
    term_kind    TEXT NOT NULL DEFAULT 'none',
    term_days    INTEGER NOT NULL DEFAULT 0,
    term_text    TEXT NOT NULL DEFAULT '',
    until        INTEGER,
    pick         TEXT NOT NULL DEFAULT '{}',
    secret       INTEGER NOT NULL DEFAULT 0,
    tv           INTEGER NOT NULL DEFAULT 0,
    seen         INTEGER NOT NULL DEFAULT 0,
    used_at      INTEGER,
    noted        INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL,
    given_at     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS boons_hero ON boons (character_id, status);
CREATE INDEX IF NOT EXISTS boons_camp ON boons (campaign_id, status);
CREATE TABLE IF NOT EXISTS boon_book (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    spec        TEXT NOT NULL,
    gone        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS boon_show (
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    n           INTEGER NOT NULL DEFAULT 0,
    ids         TEXT NOT NULL DEFAULT '[]',
    started     REAL NOT NULL DEFAULT 0
);
CREATE TRIGGER IF NOT EXISTS boons_strip_u AFTER UPDATE OF data ON characters WHEN NEW.data LIKE '%"boons"%' AND json_valid(NEW.data)
    AND json_type(NEW.data, '$.boons') IS NOT NULL
    BEGIN UPDATE characters SET data = json_remove(NEW.data, '$.boons') WHERE id = NEW.id; END;
CREATE TRIGGER IF NOT EXISTS boons_strip_i AFTER INSERT ON characters WHEN NEW.data LIKE '%"boons"%' AND json_valid(NEW.data)
    AND json_type(NEW.data, '$.boons') IS NOT NULL
    BEGIN UPDATE characters SET data = json_remove(NEW.data, '$.boons') WHERE id = NEW.id; END;
"""


def upgrade(db):
    """Таблицы даров и столбцы, которых не было в первых."""
    db.executescript(SCHEMA + boon_band.SCHEMA)
    if "noted" not in {r[1] for r in db.execute("PRAGMA table_info(boons)")}:
        db.execute("ALTER TABLE boons ADD COLUMN noted INTEGER NOT NULL DEFAULT 0")


class Stop(Exception):
    """Отказ с понятным текстом для окна."""


def _D():
    from turntables import dnd_data
    return dnd_data


def words(v, n=150):
    return " ".join(str(v or "").split())[:n] if isinstance(v, (str, int, float)) else ""


def jload(text, empty):
    try:
        v = json.loads(text or "")
    except (TypeError, ValueError):
        return empty
    return v if isinstance(v, type(empty)) else empty


def dumps(v):
    return json.dumps(v, ensure_ascii=False)


def num(v, lo, hi, empty=None):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return lo if empty is None else empty


def plural(n, one, few, many):
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


# ---------------------------------------------------------------- дар и его числа
def spec_of(bkey, spec=None):
    """Описание дара: из книги или свой, собранный из частей."""
    return B.BY.get(bkey) or dict({"key": bkey, "kind": "blessing", "name": "Дар", "icon": "u-magic", "line": "", "text": "", "parts": []}, **(spec or {}))


def _box(x):
    """Что нужно функциям fx и nums: имя, ключ счётчика, выбор."""
    return SimpleNamespace(name=x["name"], res=f"boon_{x['id']}", pick=x.get("pick") or {})


def own_fx(spec, b):
    """Эффекты своего дара из частей."""
    fxs, uses = [], spec.get("uses")
    if uses:
        fxs.append(B.R(b, uses[0], uses[1]))
    for i, p in enumerate(spec.get("parts") or []):
        k, n, key, pay = p["k"], p.get("n"), f"{b.res}_{i}", {"res": b.res, "n": 1} if uses else {}
        if k == "save":
            fxs.append({"check_add": {"sv:" + p["ab"]: n}})
        elif k == "speed":
            fxs.append({"speed": n})
        elif k == "def":
            fxs.append({p["w"]: [f"{dict(B.DTS)[p['dt']]} ({b.name})"]})
        elif k == "sense":
            fxs.append({"darkvision": n} if p["w"] == "dv" else {"senses": [f"{'Истинное' if p['w'] == 'true' else 'Слепое'} зрение {n} фт. ({b.name})"]})
        elif k == "skill" and p["w"] != "prof":
            fxs.append({"check_add": {"sk:" + p["sk"]: n}} if p["w"] == "add" else {"adv": {"sk:" + p["sk"]: b.name}})
        elif k == "adv":
            fxs.append({"notes": {"sv:*": B.MAGIC}} if p["ab"] == "*" else {"adv": {"sv:" + p["ab"]: b.name}})
        elif k == "spell":
            sp = _D().SPELLS_BY_ID.get(p["sp"])
            if sp:
                fxs.append(B.spell(sp["en"], {"res": b.res, "n": n or 1} if uses else "free"))
        elif k == "die":
            fxs.append({"own_die": [{"key": key, "name": b.name, "die": p["die"], **({} if p["w"] == "*" else {"on": [p["w"]]}), **pay}]})
        elif k == "heal":
            fxs.append(B.ACT(key, b.name, econ=p["econ"], effect="heal", dice=str(n), self=1, note="на себя", **pay))
        elif k == "hit":
            fxs.append({"on_hit": [{"key": key, "name": b.name, "dice": p["dice"], "dt": dict(B.DTS)[p["dt"]], "when": "weapon"}]})
    return B.FX(*fxs) if fxs else {}


def own_nums(spec):
    out = {"ab": {}}
    for p in spec.get("parts") or []:
        if p["k"] == "ab":
            was = out["ab"].get(p["ab"], (0, 0))
            out["ab"][p["ab"]] = (was[0] + p["n"], max(was[1], p["cap"]))
        elif p["k"] in ("ac", "hp"):
            out[p["k"]] = out.get(p["k"], 0) + p["n"]
        elif p["k"] == "save":
            out.setdefault("saves", []).append((p["ab"], p["n"]))
        elif p["k"] == "speed":
            out["walk"] = out.get("walk", 0) + p["n"]
        elif p["k"] == "skill" and p["w"] == "prof":
            out.setdefault("skills", []).append(p["sk"])
    return out


def given(data):
    return [x for x in (data or {}).get("boons") or [] if isinstance(x, dict) and x.get("id")]


def fx_of(x):
    s = spec_of(x["key"], x.get("spec"))
    fx = s["fx"](_box(x)) if s.get("fx") else {} if x["key"] in B.BY else own_fx(s, _box(x))
    # несколько действий одного дара — варианты одной строки «Дары» в окне действия
    return dict(fx, **{k: [dict(a, feat=x["name"]) for a in fx[k]] for k in ("act", "stance") if fx.get(k)})


def rows(data):
    """Дары героя строками умений — для dnd_data.compute."""
    return [(1, x["name"], "", {"picks": [], "fx": fx_of(x)}, False) for x in given(data)]


def nums(data):
    """Числа даров, которых у умений класса не бывает: у каждого — имя дара."""
    out = {"ab": [], "hp": [], "ac": [], "save": [], "slot9": 0, "walk": 0, "skills": {}, "hd2": "", "dc": []}
    for x in given(data):
        s, name = spec_of(x["key"], x.get("spec")), x["name"]
        n = s["nums"](_box(x)) if s.get("nums") else own_nums(s) if x["key"] not in B.BY else {}
        out["ab"] += [(name, a, v, cap) for a, (v, cap) in (n.get("ab") or {}).items()]
        out["hp"] += [(name, n["hp"])] if n.get("hp") else []
        out["ac"] += [(name, n["ac"])] if n.get("ac") else []
        out["save"] += [(name, "*", n["save"])] if n.get("save") else []
        out["save"] += [(name, a, v) for a, v in n.get("saves") or []]
        out["slot9"] += n.get("slot9") or 0
        out["walk"] += n.get("walk") or 0
        out["hd2"] = out["hd2"] or (name if n.get("hd2") else "")
        for sk in ([k["id"] for k in _D().SKILLS] if n.get("skills") is True else n.get("skills") or []):
            out["skills"].setdefault(sk, name)
        if s.get("dc"):
            out["dc"].append((name, *s["dc"]))
    return out


def merge(data):
    """Лист вместе с чертами, которые дал дар: только на время расчёта."""
    got = [x for x in given(data) if x["key"] == "feat" and (x.get("pick") or {}).get("feat") in _D().FEATS_BY_ID]
    if not got:
        return data
    ch = dict(data.get("choices")) if isinstance(data.get("choices"), dict) else {}
    feats = list(data.get("feats") or [])
    for x in got:
        f = x["pick"]["feat"]
        if f not in feats:
            feats.append(f)
            if x["pick"].get("ab"):
                ch[f"asi_{f}"] = [x["pick"]["ab"]]
    return dict(data, feats=feats, choices=ch)


def senses(calc):
    """Чувства от даров одной строкой — для поля (turntables/vtt.py)."""
    return ", ".join(s for x in (calc.get("boon") or {}).get("list") or [] for s in fx_of(x).get("senses") or [])


def save_add(bn, ab):
    return sum(v for _n, a, v in bn["save"] if a in ("*", ab))


def slot9(calc, slots):
    """«Дар высшей магии»: ещё одна ячейка 9 круга, если хоть одна уже есть. slots — [число по кругам]."""
    n = ((calc or {}).get("boon") or {}).get("slot9")
    return list(slots[:8]) + [slots[8] + n] if n and len(slots) > 8 and slots[8] else slots


def spell_nums(data, bn, scores, prof, spell):
    """Сл и атака заклинаний даров: {id: {ability, dc, attack}}. Сл из книги (15) — всегда она; у героя без своей магии
    остальные считаются от лучшей из Интеллекта, Мудрости и Харизмы."""
    D, out = _D(), {}
    fixed = {sp["id"]: (name, dc) for name, en, dc in bn["dc"] for sp in [D.spell_by_en(en)] if sp}
    for i, (name, dc) in fixed.items():
        out[i] = {"ability": name, "dc": dc, "attack": D.fmt_mod(dc - 8)}
    if not spell:
        ab = max(("int", "wis", "cha"), key=lambda a: scores[a])
        m = D.mod(scores[ab]) + prof
        for x in given(data):
            for names in (fx_of(x).get("spells") or {}).values():
                for sp in filter(None, map(D.spell_by_en, names)):
                    out.setdefault(sp["id"], {"ability": dict(B.AB)[ab], "dc": 8 + m, "attack": D.fmt_mod(m)})
    return out


def fixed_nums(nums_, bn):
    """Сл из книги не меняется и вписанной вручную на листе."""
    for name, en, dc in bn["dc"]:
        n = nums_.get((_D().spell_by_en(en) or {}).get("id"))
        if n and n["ability"] == name:
            n.update(dc=dc, attack=_D().fmt_mod(dc - 8))


def finish(out, data):
    """Последний шаг расчёта: способы накладывания («Быстрое заклинание», «Восстановление заклинаний») и «половина хитов»."""
    fx = out["fx"]
    if any(a.get("dice") == "half_max" for a in fx.get("act") or ()):
        fx["act"] = [dict(a, dice=str(max(1, (out["hp"] or 0) // 2))) if a.get("dice") == "half_max" else a for a in fx["act"]]
    ways = [w for x in given(data) for w in fx_of(x).get("boon_way") or ()]
    for w in ways:
        for sp in out["spells"]:
            if sp["level"] < 1 or not sp["castable"] or sp.get("ritual_only") or w["spell"] not in ("*", sp["id"]):
                continue
            if w.get("res"):
                way = _D().cast_way({"res": w["res"], "n": 1}, sp)
            elif any(x["id"] == "slot" for x in sp["ways"]):
                way = {"id": w["id"], "label": "ячейкой, бонусным действием", "slot": "any", "res": None, "n": 0, "note": w["name"], "econ": w["econ"]}
            else:
                continue
            if all(x["id"] != way["id"] for x in sp["ways"]):
                sp["ways"].append(way)


# ---------------------------------------------------------------- хранение
def row_view(r):
    """Строка таблицы → дар с именем и видом."""
    x = dict(r)
    own = jload(x["spec"], {})
    s = spec_of(x["bkey"], own)
    x.update(key=x["bkey"], spec=own if x["bkey"] not in B.BY else {}, pick=jload(x["pick"], {}), heroes=[i for i in jload(x["heroes"], []) if isinstance(i, int)],
             name=s["name"], kind=s["kind"], icon=s.get("icon") or B.KIND_ICON[s["kind"]], s=s)
    if x["bkey"] == "feat" and x["pick"].get("feat") in _D().FEATS_BY_ID:
        x["name"] = "Новая черта: " + _D().FEATS_BY_ID[x["pick"]["feat"]]["name"]
    return x


def over(x, wt):
    return x["until"] is not None and wt is not None and wt >= x["until"]


def counters(db, chid):
    """Сколько осталось в счётчиках даров героя: {ключ: число}. Нет в трекере — ещё полон."""
    r = db.execute("SELECT data FROM character_state WHERE character_id = ?", (chid,)).fetchone()
    return {x["key"]: num(x.get("cur"), 0, 999) for x in jload(r[0], {}).get("resources") or [] if isinstance(x, dict) and str(x.get("key") or "").startswith("boon_")} if r else {}


def hero_rows(db, chid):
    """Выданные дары героя в его нынешней кампании: действующие и закончившиеся, on — действует ли."""
    got = db.execute("SELECT b.*, c.world_time AS wt FROM boons b JOIN characters h ON h.id = b.character_id JOIN campaigns c ON c.id = b.campaign_id"
                     " WHERE b.character_id = ? AND b.status = 'given' AND h.campaign_id = b.campaign_id ORDER BY b.id", (chid,)).fetchall()
    if not got:
        return []
    left, out = counters(db, chid), []
    for r in got:
        x = row_view(r)
        uses = x["s"].get("uses")
        x["cur"] = left.get(f"boon_{x['id']}", uses[0]) if uses else None
        x["over"] = over(x, x["wt"])
        x["empty"] = bool(uses and x["s"].get("gone") and not x["cur"])
        x["on"] = not x["over"] and not x["empty"]
        out.append(x)
    return out


def load(db, row, data):
    """app.character_info: положить в лист действующие дары (или убрать чужие, если лист пришёл с ними)."""
    data.pop("boons", None)
    got = [{k: x[k] for k in ("id", "key", "name", "kind", "icon", "pick", "spec")} for x in hero_rows(db, row["id"]) if x["on"]]
    if got:
        data["boons"] = got


def bless_items(db, chid, items):
    """Дар на оружии: метка живёт только в памяти, пока дар действует, а оружие у своего героя (app.load_items)."""
    from turntables import daily_tags
    for it in items:
        if any(str(t["k"]).startswith(TAG) for t in daily_tags.tags(it["data"])):
            it["data"]["daily"] = [t for t in daily_tags.tags(it["data"]) if not str(t["k"]).startswith(TAG)]
    arms = {it["id"]: it for it in items if it["kind"] == "weapon"}
    if not arms:
        return
    for x in hero_rows(db, chid):
        it = arms.get(x["pick"].get("item")) if x["on"] and x["key"] in ("weapon", "slaying") else None
        if it is None or x["key"] == "weapon" and it["data"].get("magic"):
            continue
        tag = {"k": f"{TAG}{x['id']}", "by": chid, "n": x["name"], "hit": 1, "dmg": 1, "mag": 1}
        if x["key"] == "slaying":
            if x["pick"].get("foe") not in SLAYERS:
                continue
            tag.update(slayer=SLAYERS[x["pick"]["foe"]][0], t="враги: " + SLAYERS[x["pick"]["foe"]][1])
        it["data"]["daily"] = daily_tags.tags(it["data"]) + [tag]


def is_boon(key):
    return bool(re.fullmatch(r"boon_\d+", str(key or "")))


# ---------------------------------------------------------------- выбор внутри дара
def pick_text(x):
    """Что выбрано, словами. Пусто — выбирать нечего или ещё не выбрано."""
    p, k = x["pick"], (x["s"].get("pick") or {}).get("k")
    D = _D()
    if k == "asi":
        ab = p.get("ab") or []
        return f"{dict(B.AB)[ab[0]]} +2" if len(ab) == 1 else ", ".join(f"{dict(B.AB)[a]} +1" for a in ab)
    if k in ("quick", "mastery"):
        return f"«{D.SPELLS_BY_ID[p['spell']]['name']}»" if p.get("spell") in D.SPELLS_BY_ID else ""
    if k == "plane":
        return p.get("plane") or ""
    if k in ("weapon", "slayer"):
        return (p.get("name") or "") + (", " + SLAYERS[p["foe"]][1] if p.get("foe") in SLAYERS else "")
    return ""


def picked(x):
    """Выбор сделан (или выбирать нечего)."""
    k, p = (x["s"].get("pick") or {}).get("k"), x["pick"]
    return not k or bool(p.get({"asi": "ab", "quick": "spell", "mastery": "spell", "plane": "plane", "weapon": "item", "slayer": "item", "feat": "feat"}[k]))


def free_feats(calc, banned=()):
    """Черты без выбора внутри (кроме характеристики), которых у героя ещё нет и чьи требования выполнены."""
    from turntables import class_options as CO
    D, have, out = _D(), {f["id"] for f in calc.get("feats") or []}, []
    for f in D.FEATS_BY_ID.values():
        sets = [p["set"] for p in (CO.FEAT_RULES.get(f["id"]) or {}).get("picks") or []]
        if f["id"] in have or f["id"] in banned or any(s != f"asi_{f['id']}" for s in sets) or not D.feat_requirement(f["id"], calc)[0]:
            continue
        out.append((f["id"], f["name"], list(CO.FEAT_ASI.get(f["id"]) or [])))
    return sorted(out, key=lambda r: r[1])


def pick_fields(key, ch, items, banned=()):
    """Поля выбора для героя: [{"n": имя, "t": подпись, "o": [[значение, подпись]], "by": {черта: [характеристики]}}]."""
    k, D, calc = (B.BY.get(key, {}).get("pick") or {}).get("k"), _D(), ch["calc"]
    arms = [it for it in items if it["kind"] == "weapon" and it["qty"] > 0]
    if k == "weapon":
        return [{"n": "item", "t": "Оружие", "o": [[str(it["id"]), it["name"]] for it in arms if not it["data"].get("magic") and not it["data"].get("unid")]}]
    if k == "slayer":
        blade = lambda it: "меч" in it["name"].lower() or (it["data"].get("base") or it["data"].get("wid") or it["data"].get("srd")) in SWORDS  # noqa: E731
        return [{"n": "item", "t": "Меч", "o": [[str(it["id"]), it["name"]] for it in arms if blade(it)]},
                {"n": "foe", "t": "Враг", "o": [[f, v[1].capitalize()] for f, v in SLAYERS.items()]}]
    if k == "quick":
        return [{"n": "spell", "t": "Заклинание", "o": [[s["id"], s["name"]] for s in calc["spells"] if 1 <= s["level"] <= 3 and s["time"].startswith("1 действие")]}]
    if k == "mastery":
        return [{"n": "spell", "t": "Заклинание 1 круга", "o": [[s["id"], s["name"]] for s in sorted(D.SPELLS_BY_ID.values(), key=lambda s: s["name"])
                                                                if s["level"] == 1 and {"sorcerer", "warlock", "wizard"} & set(s.get("classes") or [])]}]
    if k == "plane":
        return [{"n": "plane", "t": "План", "o": [[p, p] for p in B.PLANES]}]
    if k == "asi":
        o = [[a, n] for a, n in B.AB]
        return [{"n": "ab1", "t": "Первая +1", "o": o}, {"n": "ab2", "t": "Вторая +1", "o": o}]
    if k == "feat":
        rows_ = free_feats(calc, banned)
        return [{"n": "feat", "t": "Черта", "o": [[i, n] for i, n, _a in rows_]},
                {"n": "ab", "t": "Характеристика +1", "o": [[a, n] for a, n in B.AB], "by": {i: a for i, _n, a in rows_}}]
    return []


def pick_clean(key, raw, ch, items, banned=()):
    """Присланный выбор → чистый. Ничего не выбрано — {}; чужое или неподходящее — отказ."""
    raw, fields = raw if isinstance(raw, dict) else {}, pick_fields(key, ch, items, banned)
    if not fields or not str(raw.get(fields[0]["n"]) or ""):
        return {}
    got = {}
    for f in fields:
        v = str(raw.get(f["n"]) or "")
        allowed = f["by"].get(got.get("feat")) if f.get("by") else [o[0] for o in f["o"]]
        if f.get("by") and not allowed:
            continue
        if v not in allowed:
            raise Stop(f"{f['t']}: выберите из списка.")
        got[f["n"]] = v
    if key == "asi":
        ab = list(dict.fromkeys((got["ab1"], got["ab2"])))
        score = {a["id"]: a.get("own_score", a["score"]) for a in ch["calc"]["abilities"]}
        if any(score[a] >= 30 for a in ab):
            raise Stop("Выше 30 характеристика не растёт.")
        return {"ab": ab}
    if "item" in got:
        it = next(i for i in items if str(i["id"]) == got["item"])
        got.update(item=it["id"], name=it["name"])
    if key == "mastery":
        got["en"] = _D().SPELLS_BY_ID[got["spell"]]["en"]
    return got


# ---------------------------------------------------------------- свой дар
def clean_own(f):
    """Форма своего дара → описание."""
    D, kind = _D(), f.get("kind") if f.get("kind") in B.KINDS else "blessing"
    name = words(f.get("name"), 75)
    if not name:
        raise Stop("Впишите название дара.")
    uses = num(f.get("uses"), 0, 20, 0)
    reset = "none" if kind == "charm" else f.get("reset") if f.get("reset") in B.RESET else "long"
    parts = []
    for p in (f.get("parts") if isinstance(f.get("parts"), list) else [])[:12]:
        if not isinstance(p, dict) or p.get("k") not in B.PART:
            continue
        _k, title, fields = B.PART[p["k"]]
        one = {"k": p["k"]}
        for n, t, how, opt in fields:
            v = p.get(n)
            if how == "num":
                if str(v or "").strip() == "" and not (n == "n" and p["k"] == "skill" and p.get("w") != "add"):
                    raise Stop(f"{title}: впишите «{t.rstrip('.')}».")
                one[n] = num(v, *opt)
            else:
                known = {s["id"] for s in D.SKILLS} if how == "skill" else D.SPELLS_BY_ID if how == "spell" else dict(opt)
                if v not in known:
                    raise Stop(f"{title}: выберите «{t}».")
                one[n] = v
        parts.append(one)
    if kind == "charm" and not uses and any(p["k"] in B.SPENDS for p in parts):
        raise Stop("Чары тратятся: впишите, сколько раз их можно применить.")
    if uses and not any(p["k"] in B.SPENDS for p in parts):
        parts_text = "Применения тратят заклинание, кость к броску или лечение. Добавьте одну из этих частей или уберите число."
        raise Stop(parts_text)
    text = words(f.get("text"), 750)
    if not parts and not text:
        raise Stop("Добавьте хотя бы одну часть или опишите дар словами.")
    out = {"name": name, "kind": kind, "icon": f.get("icon") if f.get("icon") in OWN_ICONS else B.KIND_ICON[kind], "text": text, "parts": parts,
           "uses": [uses, reset] if uses else None, "gone": kind == "charm" and bool(uses)}
    out["line"] = own_line(out)
    return out


OWN_ICONS = ("u-sun", "u-moon", "u-leaf", "u-flame", "u-water", "u-weather", "u-frozen", "u-heart", "u-shield", "u-combat", "u-eye", "u-magic", "u-spell",
             "u-crown", "u-gem", "u-clover", "u-skull", "u-swirl", "u-book", "u-fly", "u-run", "u-crest", "u-tower", "u-hourglass")


def part_text(p):
    D, k = _D(), p["k"]
    ab = lambda a: B.AB_IN[a]  # noqa: E731
    if k == "ab":
        return f"{dict(B.AB)[p['ab']]} +{p['n']}, до {p['cap']}"
    if k == "ac":
        return f"+{p['n']} к КД"
    if k == "save":
        return f"+{p['n']} к спасброскам" + ("" if p["ab"] == "*" else f" {ab(p['ab'])}")
    if k == "hp":
        return f"+{p['n']} к максимуму хитов"
    if k == "speed":
        return f"Скорость +{p['n']} фт."
    if k == "def":
        return ("Иммунитет" if p["w"] == "immune" else "Сопротивление") + f": {dict(B.DTS)[p['dt']]}"
    if k == "sense":
        return {"dv": "Тёмное", "true": "Истинное", "blind": "Слепое"}[p["w"]] + f" зрение {p['n']} фт."
    if k == "skill":
        n = D.SKILLS_BY_ID[p["sk"]]["name"]
        return f"Владение: {n}" if p["w"] == "prof" else f"{n}: +{p['n']}" if p["w"] == "add" else f"{n}: преимущество"
    if k == "adv":
        return "Преимущество на спасброски " + ("от магии" if p["ab"] == "*" else ab(p["ab"]))
    if k == "spell":
        sp = D.SPELLS_BY_ID.get(p["sp"])
        return f"«{sp['name']}» без ячейки" + (f", зарядов {p['n']}" if (p.get("n") or 1) > 1 else "") if sp else ""
    if k == "die":
        return f"+{p['die']} к " + {"*": "своему броску", "atk": "своей атаке", "save": "своему спасброску", "check": "своей проверке"}[p["w"]]
    if k == "heal":
        return f"Лечение: {p['n']} " + ("бонусным действием" if p["econ"] == "bonus" else "действием")
    if k == "hit":
        return f"+{p['dice']} при попадании: {dict(B.DTS)[p['dt']]}"
    return ""


def own_line(spec):
    return ". ".join(filter(None, map(part_text, spec["parts"])))[:200] or spec["text"][:120]


def full_text(s):
    """Правило дара целиком: у своего — части и слова Мастера."""
    if s.get("key") in B.BY:
        return s["text"]
    t = ". ".join(filter(None, map(part_text, s.get("parts") or [])))
    return " ".join(x for x in (t + "." if t else "", s.get("text") or "") if x)


def uses_text(s):
    u = s.get("uses")
    if not u:
        return ""
    n = f"{u[0]} {plural(u[0], 'раз', 'раза', 'раз')}" if s.get("key") != "restoration" else f"{u[0]} зарядов"
    return n + {"none": "", "short": " до короткого или долгого отдыха", "long": " до долгого отдыха", "week": " в 7 дней"}[u[1]]


def sheet_rows(ch):
    """Группа «Дары» для lss_skills: [(название, текст)] — лист, печать, выгрузка."""
    out = []
    for x in given(ch["data"]):
        s = spec_of(x["key"], x.get("spec"))
        t = pick_text(dict(x, s=s))
        out.append((x["name"], full_text(s) + (f" Выбрано: {t}." if t else "")))
    return out


def actions(ch):
    """Дары, которые применяют в окне «Действие»: [{name, desc, fx, econ}]."""
    out = []
    for x in given(ch["data"]):
        fx = fx_of(x)
        acts = (fx.get("act") or []) + (fx.get("stance") or [])
        if acts:
            econ = acts[0].get("econ")
            out.append({"name": x["name"], "desc": full_text(spec_of(x["key"], x.get("spec"))), "fx": fx, "econ": econ if econ in ("action", "bonus", "reaction") else "special"})
    return out


def counter_texts(calc, data=None):
    """Пояснения к счётчикам даров — для resource_help."""
    return [(x["name"], full_text(spec_of(x["key"], x.get("spec")))) for x in (calc.get("boon") or {}).get("list") or []]


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("boons",)          # что умеет возвращать «Отменить»

    def heroes_of(cid):
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] != "dead"]

    def one(bid):
        r = get_db().execute("SELECT * FROM boons WHERE id = ?", (bid,)).fetchone()
        return row_view(r) if r else None

    def banned(cid):
        return a.campaign_rules(cid).get("feats_banned") or ()

    def quiet(cid, fn):
        """Тайное и заготовки не меняют версию кампании: чужой планшет не заметит, что что-то произошло."""
        db = get_db()
        v = db.execute("SELECT live_version FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        out = fn()
        db.execute("UPDATE campaigns SET live_version = ? WHERE id = ?", (v, cid))
        return out

    def log(cid, text, undo=None, secret=False):
        if secret:
            return quiet(cid, lambda: a.log_event(cid, text, "boon", gm_only=True, undo=undo))
        return a.log_event(cid, text, "boon", undo=undo)

    def giver_of(x):
        return x["giver"] or ""

    def left_text(x, wt):
        """Срок словами."""
        if x["term_kind"] == "event":
            return "До события: " + x["term_text"]
        if x["term_kind"] != "days":
            return ""
        if x["until"] is None or wt is None:
            return f"{x['term_days']} {plural(x['term_days'], 'день', 'дня', 'дней')}"
        if wt >= x["until"]:
            return "Срок вышел"
        d = -(-(x["until"] - wt) // DAY)
        return f"Ещё {d} {plural(d, 'день', 'дня', 'дней')}" if x["until"] - wt > DAY else "Последний день"

    def show(x, ch=None):
        """Дар для страницы."""
        s, wt = x["s"], x.get("wt")
        uses = s.get("uses")
        return {"id": x["id"], "key": x["key"], "name": x["name"], "kind": x["kind"], "kind_name": B.KINDS[x["kind"]], "icon": x["icon"], "line": s.get("line") or "",
                "text": full_text(s), "hand": s.get("hand") or "", "giver": giver_of(x), "giver_kind": x["giver_kind"], "giver_icon": B.GIVER_ICON.get(x["giver_kind"], "u-magic"),
                "why": x["why"], "left": left_text(x, wt), "cur": x.get("cur"), "max": uses[0] if uses else None, "back": B.RESET[uses[1]] if uses and uses[1] != "none" else "",
                "ready": picked(x), "chosen": pick_text(x), "pick_name": (s.get("pick") or {}).get("t", ""), "secret": bool(x["secret"]), "on": x.get("on", True),
                "over": x.get("over", False), "empty": x.get("empty", False), "hero": ch["name"] if ch else "", "hero_id": x["character_id"]}

    # ---------------------------------------------------------------- выдача
    def head(f):
        """Поля «от кого, за что, срок» из формы."""
        kind = f.get("term_kind") if f.get("term_kind") in ("none", "days", "event") else "none"
        days, text = num(f.get("term_days"), 0, 36500, 0), words(f.get("term_text"), 150)
        if kind == "days" and not days:
            raise Stop("Впишите, на сколько дней даётся дар.")
        if kind == "event" and not text:
            raise Stop("Впишите, до какого события действует дар.")
        secret = int(bool(f.get("secret")))
        return {"giver_kind": f.get("giver_kind") if f.get("giver_kind") in dict(B.GIVERS) else "other", "giver": words(f.get("giver"), 100), "why": words(f.get("why"), 240),
                "term_kind": kind, "term_days": days if kind == "days" else 0, "term_text": text if kind == "event" else "", "secret": secret,
                "tv": int(bool(f.get("tv")) and not secret)}

    def source(cid, bkey):
        """Ключ дара из формы → (ключ, описание своего дара для хранения)."""
        if bkey in B.BY:
            return bkey, {}
        m = re.fullmatch(r"own:(\d+)", str(bkey or ""))
        r = get_db().execute("SELECT spec FROM boon_book WHERE id = ? AND campaign_id = ? AND NOT gone", (int(m[1]), cid)).fetchone() if m else None
        if r is None:
            raise Stop("Такого дара в справочнике уже нет.")
        return bkey, jload(r["spec"], {})

    def party_of(cid, ids):
        have = {ch["id"]: ch for ch in heroes_of(cid)}
        return [have[i] for i in dict.fromkeys(i for i in (ids if isinstance(ids, list) else []) if isinstance(i, int)) if i in have]

    def refuse(ch, bkey, spec):
        """Почему этому герою дар не вручить: два одинаковых благословения не складываются, эпический дар — один раз."""
        s = spec_of(bkey, spec)
        if s["kind"] == "charm" or s.get("many"):
            return ""
        same = any(x["key"] == bkey and not x["over"] for x in hero_rows(get_db(), ch["id"]))
        return f"{ch['name']}: такой дар уже есть, второй ничего не прибавит." if same else ""

    def deliver(cid, bkey, spec, chars, f, pick, snap):
        """Вручить: строка на героя. → номера."""
        for ch in chars:
            why = refuse(ch, bkey, spec)
            if why:
                raise Stop(why)
        db, c, ids = get_db(), a.get_campaign(cid), []
        s = spec_of(bkey, spec)
        until = c["world_time"] + f["term_days"] * DAY if f["term_kind"] == "days" and c["world_time"] is not None else None
        for ch in chars:
            cols = dict(f, campaign_id=cid, character_id=ch["id"], status="given", bkey=bkey, spec=dumps(spec), until=until, pick=dumps(pick), created_at=a.now(), given_at=a.now())
            cur = db.execute(f"INSERT INTO boons ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", tuple(cols.values()))
            ids.append(cur.lastrowid)
            snap.items.append({"k": f"row:boons:{cur.lastrowid}", "v": None})          # до выдачи строки не было
        who = ", ".join(ch["name"] for ch in chars)
        log(cid, f"{who}: {s['name']}" + (f". От кого: {f['giver']}" if f["giver"] else "") + (f". За что: {f['why']}" if f["why"] else ""), snap.dump(), f["secret"])
        if f["tv"]:
            on_tv(cid, ids)
        return ids

    def on_tv(cid, ids):
        get_db().execute("INSERT INTO boon_show (campaign_id, n, ids, started) VALUES (?, 1, ?, ?) ON CONFLICT(campaign_id) DO UPDATE SET"
                         " n = n + 1, ids = excluded.ids, started = excluded.started", (cid, dumps(ids), time.time()))
        if a.tv_screen()["campaign_id"] != cid and any(c["id"] == cid for c in a.tv_campaigns()):
            a.tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)
        a.bump(cid)

    def pick_for(cid, bkey, raw, chars):
        """Выбор Мастера при выдаче: только когда герой один."""
        if len(chars) != 1 or not B.BY.get(bkey, {}).get("pick"):
            return {}
        return pick_clean(bkey, raw, chars[0], a.load_items(chars[0]["id"]), banned(cid))

    def gm_act(cid, act, f):
        db = get_db()
        if act in ("give", "prepare", "edit"):
            old = None
            if act == "edit":
                old = one(num(f.get("id"), 0, 10**9))
                if old is None or old["campaign_id"] != cid or old["status"] != "draft":
                    raise Stop("Этой заготовки уже нет.")
            bkey, spec = (old["bkey"], old["spec"]) if old and old["bkey"] == f.get("key") else source(cid, f.get("key"))
            h, chars = head(f), party_of(cid, f.get("heroes"))
            if act == "give" and not chars:
                raise Stop("Отметьте, кому дар.")
            pick = pick_for(cid, bkey, f.get("pick"), chars)
            if act == "give":
                deliver(cid, bkey, spec, chars, h, pick, a.Snapshot())
                return
            cols = dict(h, bkey=bkey, spec=dumps(spec), heroes=dumps([ch["id"] for ch in chars]), pick=dumps(pick))
            if old:
                db.execute("UPDATE boons SET " + ", ".join(f"{k} = ?" for k in cols) + " WHERE id = ?", (*cols.values(), old["id"]))
            else:
                cols.update(campaign_id=cid, created_at=a.now())
                db.execute(f"INSERT INTO boons ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", tuple(cols.values()))
            return
        if act == "own_save":
            spec, oid = clean_own(f), num(f.get("id"), 0, 10**9, 0)
            if oid and db.execute("UPDATE boon_book SET spec = ? WHERE id = ? AND campaign_id = ? AND NOT gone", (dumps(spec), oid, cid)).rowcount:
                return
            db.execute("INSERT INTO boon_book (campaign_id, spec) VALUES (?, ?)", (cid, dumps(spec)))
            return
        if act == "own_del":
            db.execute("UPDATE boon_book SET gone = 1 WHERE id = ? AND campaign_id = ?", (num(f.get("id"), 0, 10**9), cid))
            return
        x = one(num(f.get("id"), 0, 10**9))
        if x is None or x["campaign_id"] != cid:
            raise Stop("Этого дара уже нет. Обновите страницу.")
        if act in ("deliver", "drop"):
            if x["status"] != "draft":
                raise Stop("Эту заготовку уже вручили или убрали.")
            snap = a.Snapshot().row("boons", x["id"])
            if act == "deliver":
                chars = party_of(cid, x["heroes"])
                if not chars:
                    raise Stop("Отметьте, кому дар: откройте заготовку.")
                pick = pick_for(cid, x["bkey"], dict(x["pick"], ab1=(x["pick"].get("ab") or [""])[0], ab2=(x["pick"].get("ab") or [""])[-1]) if x["bkey"] == "asi" else x["pick"], chars)
                deliver(cid, x["bkey"], x["spec"], chars, {k: x[k] for k in ("giver_kind", "giver", "why", "term_kind", "term_days", "term_text", "secret", "tv")}, pick, snap)
            db.execute("UPDATE boons SET status = 'done' WHERE id = ?", (x["id"],))
            if act == "drop":
                log(cid, f"Дар «{x['name']}»: заготовка убрана", snap.dump(), True)
            return
        if x["status"] != "given":
            raise Stop("Этого дара у героя уже нет.")
        ch = a.get_character(x["character_id"])
        if act == "take":
            snap = a.Snapshot().row("boons", x["id"])
            db.execute("UPDATE boons SET status = 'taken' WHERE id = ?", (x["id"],))
            if not x["secret"]:
                a.notify_owner(ch, f"{ch['name']}: дар забрали. {x['name']}", url_for("character_view", cid=ch["id"]))
            log(cid, f"{ch['name']}: дар забрали. {x['name']}", snap.dump(), x["secret"])
            return
        if act == "refill":
            uses = x["s"].get("uses")
            if not uses:
                return
            snap = a.Snapshot().char(ch["id"]).row("boons", x["id"])
            fill(ch["id"], x)
            db.execute("UPDATE boons SET used_at = NULL WHERE id = ?", (x["id"],))
            log(cid, f"{ch['name']}: применения вернулись. {x['name']}", snap.dump(), x["secret"])
            return
        if act == "tv":
            if x["secret"]:
                raise Stop("Тайный дар на телевизор не выводится.")
            on_tv(cid, [x["id"]])
            return
        if act == "tv_off":
            db.execute("UPDATE boon_show SET ids = '[]', n = n + 1 WHERE campaign_id = ?", (cid,))
            a.bump(cid)
            return
        abort(400)

    def fill(chid, x):
        """Счётчик дара — снова полный."""
        st = a.load_char_state(chid)
        for r in st["resources"]:
            if r.get("key") == f"boon_{x['id']}":
                r["cur"] = r["max"] = x["s"]["uses"][0]
        a.save_char_state(chid, st)

    # ---------------------------------------------------------------- страницы
    def book(cid):
        """Справочник: книга и свои дары кампании."""
        def card(key, s, own=0):
            return {"key": key, "own": own, "name": s["name"], "kind": s["kind"], "icon": s.get("icon") or B.KIND_ICON[s["kind"]], "line": s.get("line") or "", "text": full_text(dict(s, key=key)),
                    "hand": s.get("hand") or "", "uses": uses_text(dict(s, key=key)), "days": s.get("days") or 0, "pick": bool(s.get("pick")), "spec": s if own else None}
        out = [card(s["key"], s) for s in sorted(B.BOOK, key=lambda s: (list(B.KINDS).index(s["kind"]), bool(s.get("many")), s["name"]))]
        return out + [card(f"own:{r['id']}", jload(r["spec"], {}), r["id"]) for r in get_db().execute("SELECT * FROM boon_book WHERE campaign_id = ? AND NOT gone ORDER BY id", (cid,))]

    @app.route("/campaign/<int:cid>/boons")
    @a.login_required
    def boons_page(cid):
        c = a.get_campaign(cid)
        if not a.is_admin():
            abort(404)
        party = heroes_of(cid)
        live = [dict(id=ch["id"], name=ch["name"], level=ch["calc"]["level"], rows=[show(x, ch) for x in hero_rows(get_db(), ch["id"])]) for ch in party]
        names = {ch["id"]: ch["name"] for ch in party}
        drafts = [dict(show(dict(x, wt=None)), who=", ".join(names[i] for i in x["heroes"] if i in names), tv=bool(x["tv"]),
                       form={"id": x["id"], "key": x["bkey"], "heroes": [i for i in x["heroes"] if i in names], "pick": x["pick"],
                             **{k: x[k] for k in ("giver_kind", "giver", "why", "term_kind", "term_days", "term_text", "secret", "tv")}})
                  for x in map(row_view, get_db().execute("SELECT * FROM boons WHERE campaign_id = ? AND status = 'draft' ORDER BY id DESC", (cid,)))]
        D = _D()
        forms = {"book": book(cid), "party": [{k: h[k] for k in ("id", "name", "level")} | {"has": [r["key"] for r in h["rows"] if r["on"]], "bless": sum(1 for r in h["rows"] if r["on"] and r["kind"] == "blessing")} for h in live],
                 "givers": B.GIVERS, "factions": a.app.jinja_env.globals["faction_names"](cid), "parts": B.PARTS, "icons": OWN_ICONS, "kinds": list(B.KINDS.items()),
                 "resets": [(k, v) for k, v in B.RESET.items()], "skills": [(s["id"], s["name"]) for s in D.SKILLS],
                 "spells": [(s["id"], f"{s['name']}, {s['level'] or 'заговор'}" + (" круг" if s["level"] else "")) for s in sorted(D.SPELLS_BY_ID.values(), key=lambda s: s["name"])],
                 "clock": c["world_time"] is not None}
        return render_template("boons.html", c=c, live=[h for h in live if h["rows"]], drafts=drafts, book=forms["book"], forms=forms, kinds=B.KINDS_MANY, notes=B.KIND_NOTE)

    @app.route("/campaign/<int:cid>/boons/options")
    @a.login_required
    def boons_options(cid):
        """Поля выбора внутри дара для одного героя."""
        a.get_campaign(cid)
        if not a.is_admin():
            abort(404)
        ch = next((h for h in heroes_of(cid) if h["id"] == request.args.get("hero", type=int)), None) or abort(404)
        return {"fields": pick_fields(request.args.get("key", ""), ch, a.load_items(ch["id"]), banned(cid))}

    @app.post("/campaign/<int:cid>/boons/act")
    @a.login_required
    def boons_act(cid):
        a.get_campaign(cid)
        if not a.is_admin():
            abort(403)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        try:
            gm_act(cid, request.form.get("act", ""), jload(request.form.get("body"), {}))
        except Stop as e:
            db.rollback()
            return {"ok": False, "error": str(e)}, 409
        db.commit()
        return {"ok": True}

    def mine(bid):
        """Дар своего героя: игроку — его, Мастеру — любой. Заготовку игрок не отличит от несуществующего."""
        x = one(bid)
        if x is None or x["status"] != "given" or x["character_id"] is None:
            abort(404)
        ch = a.get_character(x["character_id"])
        if not a.is_admin() and ch["owner_id"] != a.current_user()["id"]:
            abort(404)
        return x, ch

    @app.post("/boon/<int:bid>/pick")
    @a.login_required
    def boon_pick(bid):
        """Выбор, который Мастер оставил игроку: один раз. Мастер может поменять."""
        mine(bid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        x, ch = mine(bid)
        cid = x["campaign_id"]
        try:
            if ch["campaign_id"] != cid:
                raise Stop("Герой сейчас в другой кампании.")
            if picked(x) and not a.is_admin():
                raise Stop("Выбор уже сделан. Поменять его может Мастер.")
            pick = pick_clean(x["bkey"], jload(request.form.get("body"), {}), ch, a.load_items(ch["id"]), banned(cid))
            if not pick:
                raise Stop("Выберите из списка.")
        except Stop as e:
            db.rollback()
            return {"ok": False, "error": str(e)}, 409
        snap = a.Snapshot().row("boons", bid)
        db.execute("UPDATE boons SET pick = ? WHERE id = ?", (dumps(pick), bid))
        now_ = one(bid)
        text = f"{ch['name']}: {now_['name']}" + (f", {pick_text(now_)}" if pick_text(now_) else "")
        log(cid, text, snap.dump(), x["secret"])
        if not a.is_admin():
            a.notify_admins(text, url_for("character_view", cid=ch["id"]) + "#boons", cid)
        db.commit()
        return {"ok": True}

    @app.post("/boon/<int:bid>/seen")
    @a.login_required
    def boon_seen(bid):
        x, ch = mine(bid)
        if ch["owner_id"] == a.current_user()["id"]:
            get_db().execute("UPDATE boons SET seen = 1 WHERE id = ?", (bid,))
            get_db().commit()
        return {"ok": True}

    # ---------------------------------------------------------------- лист, опрос, телевизор
    def hero_view(ch):
        """Раздел «Дары» на листе: владельцу и Мастеру."""
        if not a.sees_all(ch):
            return []
        out = []
        for x in hero_rows(get_db(), ch["id"]):
            if not x["on"]:
                continue
            v = show(x)
            v["fields"] = [] if v["ready"] or not (a.is_admin() or ch["owner_id"] == a.current_user()["id"]) else pick_fields(x["bkey"], ch, a.load_items(ch["id"]), banned(ch["campaign_id"]))
            out.append(v)
        return out

    def scene(x, name):
        s = x["s"]
        return {"id": x["id"], "hero": name, "name": x["name"], "kind": x["kind"], "word": B.KINDS[x["kind"]], "icon": x["icon"], "line": s.get("line") or "",
                "giver": giver_of(x), "gk": x["giver_kind"], "why": x["why"], "uses": uses_text(s), "pick": not picked(x)}

    def live(uid):
        """/live: ещё не показанные дары своих героев. Заготовок и чужого здесь нет."""
        if a.is_spectator() or a.is_admin():
            return []
        got = get_db().execute("SELECT b.*, h.name AS hname FROM boons b JOIN characters h ON h.id = b.character_id WHERE h.owner_id = ? AND h.campaign_id = b.campaign_id"
                               " AND b.status = 'given' AND NOT b.seen ORDER BY b.id LIMIT 6", (uid,)).fetchall()
        return [dict(scene(row_view(r), r["hname"]), url=url_for("character_view", cid=r["character_id"]) + "#boons") for r in got]

    def tv(cid):
        """Общая сцена: только то, что Мастер показал, и пока дар у героя."""
        r = get_db().execute("SELECT * FROM boon_show WHERE campaign_id = ?", (cid,)).fetchone()
        ids = [i for i in jload(r["ids"], []) if isinstance(i, int)] if r else []
        age = time.time() - r["started"] if r else 0
        if not ids or age > TV_HOLD:
            return None
        got = get_db().execute(f"SELECT b.*, h.name AS hname, h.portrait FROM boons b JOIN characters h ON h.id = b.character_id WHERE b.id IN ({','.join('?' * len(ids))})"
                               " AND b.campaign_id = ? AND b.status = 'given' AND NOT b.secret ORDER BY b.id", (*ids, cid)).fetchall()
        shy = {ch["id"] for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["veiled"]}
        got = [r2 for r2 in got if r2["character_id"] not in shy]
        if not got:
            return None
        d = scene(row_view(got[0]), "")
        return dict({k: d[k] for k in ("name", "kind", "word", "icon", "line", "giver", "gk", "why")}, key=f"boon-{cid}-{r['n']}", age=round(age, 2),
                    heroes=[r2["hname"] for r2 in got])

    # ---------------------------------------------------------------- трата и часы мира
    prev_save = a.save_char_state

    def save_char_state(chid, st):
        """Чары кончились — строка в журнале; «раз в 7 дней» запоминает время. Сама трата — обычный ресурс."""
        new = {r["key"]: r["cur"] for r in st.get("resources") or [] if is_boon(r.get("key"))}
        rows_ = [x for x in hero_rows(get_db(), chid) if x["cur"] and not new.get(f"boon_{x['id']}", x["cur"])] if new else []
        out = prev_save(chid, st)
        for x in rows_:
            if x["s"]["uses"][1] == "week" or x["key"] == "vitality":          # сутки после чар живучести считает boon_duty.py
                get_db().execute("UPDATE boons SET used_at = ?, noted = 0 WHERE id = ?", (x["wt"], x["id"]))
            if x["s"].get("gone"):
                h = get_db().execute("SELECT name FROM characters WHERE id = ?", (chid,)).fetchone()
                log(x["campaign_id"], f"{h['name']}: {x['name']}, последнее применение", None, x["secret"])
        return out

    a.save_char_state = save_char_state

    def clock_moved(cid, old, new):
        """Начать отсчёт срока, если часов не было; сказать, что срок вышел; вернуть «раз в 7 дней»."""
        if new is None or (cid, old, new) in g.setdefault("boon_clock", set()):
            return
        g.boon_clock.add((cid, old, new))
        db = get_db()
        for r in db.execute("SELECT b.*, h.name AS hname, h.owner_id FROM boons b JOIN characters h ON h.id = b.character_id WHERE b.campaign_id = ? AND b.status = 'given'", (cid,)).fetchall():
            x = row_view(r)
            if x["term_kind"] == "days" and x["until"] is None:
                db.execute("UPDATE boons SET until = ? WHERE id = ?", ((old if old is not None else new) + x["term_days"] * DAY, x["id"]))
                x["until"] = (old if old is not None else new) + x["term_days"] * DAY
            if x["until"] is not None and old is not None and old < x["until"] <= new:
                log(cid, f"{r['hname']}: {x['name']}, срок вышел", None, x["secret"])
                if r["owner_id"]:
                    db.execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                               (r["owner_id"], f"{r['hname']}: {x['name']}, срок вышел", url_for("character_view", cid=x["character_id"]), a.now()))
            uses = x["s"].get("uses")
            if uses and uses[1] == "week" and counters(db, x["character_id"]).get(f"boon_{x['id']}", 1) < uses[0]:
                since = x["used_at"] if x["used_at"] is not None else old if old is not None else new
                if new - since >= WEEK:
                    fill(x["character_id"], x)
                    db.execute("UPDATE boons SET used_at = NULL WHERE id = ?", (x["id"],))
                    log(cid, f"{r['hname']}: {x['name']}, снова готово", None, x["secret"])
                elif x["used_at"] is None:
                    db.execute("UPDATE boons SET used_at = ? WHERE id = ?", (since, x["id"]))

    prev_moved, prev_passed = a.world_time_moved, a.clock_passed

    def moved(cid, old, new):
        clock_moved(cid, old, new)
        return prev_moved(cid, old, new)

    def passed(cid, old, new):
        clock_moved(cid, old, new)
        return prev_passed(cid, old, new)

    a.world_time_moved, a.clock_passed = moved, passed
    a.boons_live, a.boons_tv = live, tv
    app.jinja_env.globals.update(boons_hero=hero_view)
    a.HELP["boons"] = {
        "gm": "Дар не вещь: в сумке его нет, передать или продать нельзя.\n"
              "Чары тратятся и исчезают. Благословение остаётся, пока вы его не заберёте. Эпический дар книга даёт герою 20 уровня, вы можете раньше.\n"
              "Заготовку видите только вы. Игрок узнаёт о даре, когда вы его вручите.\n"
              "Выбор внутри дара (оружие, заклинание, план) сделайте сами или оставьте игроку: он выберет один раз.\n"
              "Срок идёт по часам мира.\n"
              "О том, чего сайт сам не сделает, напоминает полоса на вашей ширме. Игроки её не видят.\n"
              "Воинов Валгаллы зовёт и водит игрок. В бою они одной строкой, «По одному» раскрывает её, «Отпустить» убирает отряд.",
        "pl": "Дар нельзя продать, передать или украсть. Чары тратятся и исчезают, благословения и эпические дары остаются с героем.\n"
              "Применения тратятся там же, где умения: в окне «Действие», у броска, в списке заклинаний.\n"
              "Призванные воины Валгаллы ходят одним ходом, ходите ими вы. «Удар отряда» бьёт всеми сразу. Через час они уходят сами."}
