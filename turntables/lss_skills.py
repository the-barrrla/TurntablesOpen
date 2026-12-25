"""Умения героя с пересказами и счётчиками: раздел «Умения» первой страницы Long Story Short и печатного листа.

Раздел собирает groups(): класс, подкласс, раса, черты, предыстория, дары Мастера; у каждого умения — пересказ
(turntables/briefs.py) с числами героя, под ним — его счётчики (их привязывает turntables/resource_help.py).
Что печатать, выбирают галочками на странице «Умения»: /character/<id>/skills; выбор хранится у героя
(таблица lss_picks) и действует и в файле для LSS (turntables/print_export.py), и в печатном листе
(templates/character_print.html). Галочки и свои строки — владелец и Мастер, карандаш у пересказа — только Мастер.

Как счётчик лежит в файле LSS: запись в data.resources и узел {"type": "resource"} в тексте раздела (своим абзацем).
Подключение: install(app_module) в app.py после briefs и до print_export.
"""
import json
import re
import sys
from datetime import datetime

from turntables import boons
from turntables import briefs
from turntables import class_options as CO
from turntables import classes_data as CD
from turntables import dnd_data as D
from turntables import hero_gifts
from turntables import inventory
from turntables import multiclass as MC
from turntables import resource_help as RH

SCHEMA = """
CREATE TABLE IF NOT EXISTS lss_picks (            -- что герой берёт в раздел умений LSS и печатного листа (turntables/lss_skills.py)
    char_id    INTEGER PRIMARY KEY REFERENCES characters(id) ON DELETE CASCADE,
    data       TEXT NOT NULL DEFAULT '{}',        -- {"off": [снятые], "on": [включённые из выключенных], "noc": [без счётчика], "own": "свои строки"}
    updated_at TEXT NOT NULL DEFAULT ''
);
"""
OWN_LIMIT = 1500
LSS_MAX = 99            # счётчик LSS — до 98: «Наложение рук» на 100 хитов остаётся словами
# «Способности X (Название)» — как это называют в листах LSS
SUB_OF = {"artificer": "специализации", "barbarian": "пути", "bard": "коллегии", "cleric": "домена", "druid": "круга",
          "fighter": "архетипа", "ranger": "архетипа", "rogue": "архетипа", "monk": "традиции", "paladin": "клятвы",
          "sorcerer": "происхождения", "warlock": "покровителя", "wizard": "традиции"}
RACE_SKIP = {"Возраст", "Размер", "Скорость", "Языки", "Язык", "Мировоззрение", "Создание персонажа", "Разновидности"}
SUB_SERVICE = {"Божественный домен", "Происхождение чародея"}      # подкласс уже выбран — строка ничего не говорит
RACE_SERVICE = {"Подрасы", "Тип существа", "Вид"}
# варианты без своего правила: называются в строке умения («Выбрано: нежить, драконы»), а не отдельной строкой
INLINE = {"favored_enemy", "dwarf_tool", "mi_class", "rc_class", "rune_ability", "scion_ability", "metallic_ability", "eldritch_ability"}
# выбор расы, у которого в правилах сайта не сказано, к какой особенности он относится
RACE_HOST = {"race_cantrip": "Заговор", "dwarf_tool": "Владение инструментами"}
REST = {"short": "короткий отдых", "long": "долгий отдых"}


def has_brief(trait):
    """Попадает ли особенность расы в раздел умений: у возраста, размера и языков пересказ нигде не показан."""
    return trait not in RACE_SKIP | RACE_SERVICE and not trait.startswith("Увеличение характеристик")


def _low(s):
    return " ".join(str(s or "").lower().replace("ё", "е").split())


def _lower1(s):
    """Со строчной буквы — кроме «ХАР», «Сл 15» и других сокращений."""
    return s[:1].lower() + s[1:] if s[:1].isalpha() and not re.match(r"[А-ЯЁA-Z]{2}|Сл\b", s) else s


def _option_name(set_id, x):
    spec = CO.OPTIONS.get(set_id) or {}
    kind = spec.get("type")
    if kind == "opt":
        return (spec["by_id"].get(x) or {}).get("name", "")
    src = {"skill": D.SKILLS_BY_ID, "spell": D.SPELLS_BY_ID, "weapon": inventory.WEAPONS}.get(kind)
    return (src.get(x) or {}).get("name", "") if src is not None else str(x) if kind == "text" else ""


# ---------- раздел ----------

def groups(ch, passport):
    """[{"title", "rows": [{id, key, name, text, short, picked, counters, sub, service}]}] — всё, что есть у героя."""
    calc = ch["calc"]
    nums = briefs.numbers(calc)
    out, hosts, seen_ids = [], {}, set()

    def row(key, name, text=None, service=False, child=False, nums=nums):
        full = briefs.text(key, nums) if key else text or ""
        rid = key or "g:" + name
        if rid in seen_ids:
            return None
        seen_ids.add(rid)
        return {"id": rid, "key": key or "", "name": name, "text": full, "short": briefs.drop_uses(full), "picked": [], "counters": [],
                "sub": child, "service": service}

    def group(title, rows, off=False):
        rows = [r for r in rows if r]
        if off:
            for r in rows:
                r["service"] = True
        if rows:
            out.append({"title": title, "rows": rows})
        return rows

    # класс и подкласс: умение, которое повторяется на других уровнях («Компетентность» 3 и 10), — одной строкой
    # мультикласс — по две группы на каждый класс; own — хозяева выборов внутри своего класса («Боевой стиль» есть у нескольких)
    first_rows, own = [], {}
    for pp in (passport or {}).get("parts") or [passport or {}]:
        first_rows.append(_class_rows(pp, pp.get("k") or calc, bool(calc.get("classes")), row, group, hosts, own))
    mine = dict(first_rows)

    # раса: особенность подрасы заменяет одноимённую особенность расы
    race, subrace, traits = calc.get("race") or {}, calc.get("subrace") or {}, {}
    for src in (race, subrace):
        for t in src.get("traits") or []:
            if isinstance(t, (list, tuple)) and len(t) >= 2 and t[0] not in RACE_SKIP and not t[0].startswith("Увеличение характеристик"):
                traits[t[0]] = t[1]
    race_rows = []
    for name, body in traits.items():
        r = row(briefs.key_trait(name, body), name, service=name in RACE_SERVICE)
        if r:
            race_rows.append(r)
            hosts.setdefault("race:" + name, r)
    title = re.sub(r"^(.+?) \((.+)\)$", r"\1, \2", calc.get("race_name") or race.get("name", ""))      # «Эльф (Высший эльф)»
    race_rows = group(f"Раса ({title})", race_rows)

    feat_rows = []
    for f in calc.get("feats") or []:
        r = row(briefs.key_feat(f["id"]), f["name"], nums=briefs.with_feat(nums, f, calc))
        if r:
            feat_rows.append(r)
            hosts[f"Черта «{f['name']}»"] = r
    feat_rows = group("Черты", feat_rows)

    bg = calc.get("background") or {}
    feat = bg.get("feature")
    if isinstance(feat, (list, tuple)) and len(feat) >= 2 and feat[0]:
        rows = group(f"Предыстория ({bg['name']})", [row(briefs.key_background(bg["id"]), feat[0])], off=True)
        if rows:
            hosts["bg"] = rows[0]

    _choices(calc, hosts, own, mine, race_rows, row, out)
    infusions = [x["name"] for x in (passport or {}).get("infusions") or []]
    if infusions:
        host = next((r for r in mine.get("artificer") or [] if "инфу" in _low(r["name"])), None)
        if host:
            host["picked"] += infusions

    gifts = (calc.get("gifts") or {}).get("given") or []
    texts = dict(hero_gifts.counters(calc))
    group("Дары Мастера", [row(None, hero_gifts.COUNTER + x["name"], texts[hero_gifts.COUNTER + x["name"]])
                           if hero_gifts.COUNTER + x["name"] in texts else row(None, x["text"][:1].upper() + x["text"][1:], "") for x in gifts])
    group(boons.GROUP, [row(None, name, text) for name, text in boons.sheet_rows(ch)])
    _counters(ch, calc, out, row)
    for g in out:
        for r in g["rows"]:
            for x in [r] + r["counters"]:       # «Дар Мастера: Огненный шар» под заголовком «Дары Мастера» — просто «Огненный шар»
                x["name"] = x["name"].removeprefix(hero_gifts.COUNTER)
            r["tail"] = "Выбрано: " + ", ".join(_lower1(x) for x in dict.fromkeys(r.pop("picked"))) + "." if r["picked"] else ""
            for k in ("text", "short") if r["tail"] else ():
                r[k] = (r[k].rstrip() + ("" if r[k].rstrip()[-1:] in ".!?" else ".") + " " if r[k].strip() else "") + r["tail"]
    return out


def _class_rows(passport, calc, many, row, group, hosts, own):
    """Умения одного класса и его подкласса — двумя группами. Возвращает (класс, строки класса)."""
    cls, sub, nums = calc.get("cls") or {}, calc.get("subclass") or {}, briefs.numbers(calc)
    mine, theirs, names, seen = [], [], set(), {}
    for lvl, name, _desc, _meta, is_sub in passport.get("features") or []:
        first = re.sub(r"\s*\(\d+\)$", "", name)        # «Дополнительная атака (2)», «Таинственный арканум (7)» — о них уже говорит первая строка
        if (is_sub, name) in names or first != name and first in seen:
            seen.setdefault(name, seen[first])
            continue
        names.add((is_sub, name))
        key = briefs.key_class(cls["id"], sub.get("id") if is_sub else None, lvl, name)
        plain = CD.BRIEF.get((cls["id"], sub.get("id") if is_sub else None, lvl, name)) or ""
        r = row(key, name, service=plain.startswith("Выбор") or bool(sub) and name in SUB_SERVICE, nums=nums)
        if r:
            (theirs if is_sub else mine).append(r)
            seen.setdefault(name, r)
    for name, r in seen.items():
        hosts.setdefault(name, r)
        own[(cls.get("id"), name)] = r
    mine = group("Классовые способности" + (f": {cls['name'].lower()} {calc['level']}" if many else ""), mine)
    group(f"Способности {SUB_OF.get(cls.get('id'), 'подкласса')} ({sub.get('name', '')})", theirs)
    return cls.get("id"), mine


def _choices(calc, hosts, own, mine, race_rows, row, out):
    """Выбранное внутри умений: воззвания, приёмы, руны — строками под своим умением; навыки, враги, заклинания — в его строке."""
    for set_id, slot in (calc.get("slots") or {}).items():
        spec, vals = CO.OPTIONS.get(set_id) or {}, (calc.get("chosen") or {}).get(set_id) or []
        if not vals or not spec or spec.get("type") == "ability":
            continue
        cid = (calc.get("set_of") or {}).get(set_id) or (calc.get("cls") or {}).get("id")
        names = slot.get("from") or []
        host = next((own[(cid, n)] for n in names if (cid, n) in own), None) or next((hosts[n] for n in names if n in hosts), None)
        if not host:
            host = next((r for n, r in hosts.items() if n.startswith("race:") and n[5:] in (RACE_HOST.get(set_id), _race_trait(calc, set_id))), None)
        if not host and set_id.startswith("bg_"):
            host = hosts.get("bg")
        if spec.get("type") != "opt" or set_id in INLINE or set_id.startswith("bg_"):
            if host:
                host["picked"] += [n for n in (_option_name(set_id, x) for x in vals) if n]
            continue
        rows = [r for r in (row(briefs.key_option(set_id, x), spec["by_id"][x]["name"], child=bool(host)) for x in vals if x in spec["by_id"]) if r]
        place = next((g["rows"] for g in out if host in g["rows"]), None) if host else mine.get(cid) or race_rows
        if place is None:
            continue
        at = place.index(host) + 1 if host else len(place)
        while host and at < len(place) and place[at]["sub"]:
            at += 1
        place[at:at] = rows


def _race_trait(calc, set_id):
    for src in (calc.get("race") or {}, calc.get("subrace") or {}):
        for p in src.get("picks") or []:
            if p.get("set") == set_id and p.get("trait"):
                return p["trait"]
    return None


def _counters(ch, calc, out, row):
    """Счётчики трекера — к умениям, которые их дают; без хозяина — отдельной группой."""
    by_name, by_key = RH._catalog(calc)
    rows = {}
    for g in out:
        for r in g["rows"]:
            rows.setdefault(_low(r["name"]), r)
    loose = []
    for key, name, mx, reset in D.resource_presets(ch["data"], calc):
        if mx <= 0:
            continue
        e = RH._find({"key": key, "name": name}, by_name, by_key)
        host = _low((e or {}).get("name"))
        r = rows.get(host) or rows.get(re.sub(r"\s*\(\d+\)$", "", host)) or rows.get(_low(name))
        if not r:
            r = row(None, name, "")
            if not r:
                continue
            rows[_low(name)] = r
            loose.append(r)
        own, part = _low(r["name"]), name.partition(": ")
        if part[2] and _low(part[0]) == own:            # «Дьявольское наследие: тьма» под «Дьявольским наследием» — просто «Тьма»
            name = part[2][:1].upper() + part[2][1:]
        r["counters"].append({"name": name, "label": "" if _low(name) == own else name, "max": int(mx), "reset": reset if reset in REST else "",
                              "rest": REST.get(reset, "")})
    if loose:
        out.append({"title": "Ещё счётчики", "rows": loose})


# ---------- выбор героя ----------

def clean_picks(raw):
    raw = raw if isinstance(raw, dict) else {}
    ids = {k: list(dict.fromkeys(str(x)[:200] for x in (raw.get(k) if isinstance(raw.get(k), list) else []) if isinstance(x, str)))[:400]
           for k in ("off", "on", "noc")}
    own = "\n".join(re.sub(r"[^\S\n]+", " ", x).strip() for x in str(raw.get("own") or "").replace("\r", "").split("\n") if x.strip())
    return dict(ids, own=own[:OWN_LIMIT])


def load_picks(db, cid):
    r = db.execute("SELECT data FROM lss_picks WHERE char_id = ?", (cid,)).fetchone()
    try:
        return clean_picks(json.loads(r["data"]) if r else {})
    except ValueError:
        return clean_picks({})


def save_picks(db, cid, picks):
    db.execute("INSERT INTO lss_picks (char_id, data, updated_at) VALUES (?, ?, ?)"
               " ON CONFLICT (char_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
               (cid, json.dumps(clean_picks(picks), ensure_ascii=False), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    db.commit()


def marked(all_groups, picks):
    """Те же группы с пометками: on — умение взято, cnt — со счётчиком."""
    off, on, noc = set(picks["off"]), set(picks["on"]), set(picks["noc"])
    for g in all_groups:
        for r in g["rows"]:
            r["on"] = r["id"] in on if r["service"] else r["id"] not in off
            r["cnt"] = bool(r["counters"]) and r["id"] not in noc
    return all_groups


def line(name, text):
    """(«ВДОХНОВЕНИЕ БАРДА», « - бонусным действием…») — строка раздела, как её пишут в LSS."""
    body = _lower1(re.sub(r"(?<!\.)(?<!\bфт)(?<!\bур)(?<!\bзм)(?<!\bч)(?<!\bмин)\.$", "", str(text or "").strip()))
    return name.upper(), f" - {body}" if body else ""


def final(all_groups, picks, limit=None):
    """Раздел после галочек: [{"title", "rows": [{name, say, caps, body, counters, sub}]}] и свои строки героя.
    limit — счётчик не меньше этого числа остаётся словами (LSS); без limit — все счётчики (печатный лист)."""
    out = []
    for g in marked(all_groups, picks):
        rows = []
        for r in g["rows"]:
            if not r["on"]:
                continue
            cnt = [c for c in r["counters"] if not limit or c["max"] < limit] if r["cnt"] else []
            say = r["short"] if len(cnt) == len(r["counters"]) and cnt else r["text"]       # без счётчика «раз за отдых» остаётся словами
            caps, body = line(r["name"], say)
            rows.append({"id": r["id"], "key": r["key"], "name": r["name"], "say": say, "caps": caps, "body": body, "counters": cnt, "sub": r["sub"]})
        if rows:
            out.append({"title": g["title"], "rows": rows})
    return out, [x for x in picks["own"].split("\n") if x]


# ---------- раздел в файле LSS ----------

def _p(*parts):
    """Абзац ProseMirror: части — строка или (строка, метка, …)."""
    content = [{"type": "text", "text": x} if isinstance(x, str) else {"type": "text", "marks": [{"type": m} for m in x[1:]], "text": x[0]}
               for x in parts if x and (isinstance(x, str) or x[0])]
    return {"type": "paragraph", "content": content} if content else {"type": "paragraph"}


def lss_text(section, own, stamp):
    """(документ раздела «traits», {id: счётчик}) для файла LSS; stamp — миллисекунды для номеров."""
    content, res = [], {}
    for g in section:
        if content:
            content.append(_p())
        content.append(_p((g["title"] + ":", "bold", "underline")))
        for r in g["rows"]:
            content.append(_p((r["caps"], "bold"), r["body"]))
            for c in r["counters"]:
                rid = f"resource-{stamp + len(res)}"
                one = {"id": rid, "name": c["name"], "current": c["max"], "max": c["max"], "location": "traits"}
                if c["reset"]:                  # короткий отдых в LSS — оба флага: счётчик вернётся и на долгом
                    one.update(isLongRest=True, icon=f"{c['reset']}-rest", **({"isShortRest": True} if c["reset"] == "short" else {}))
                res[rid] = one
                content.append({"type": "resource", "attrs": {"id": rid, "textName": "traits"}})
    if own:
        if content:
            content.append(_p())
        content += [_p((caps_title(x), "bold"), x.strip()[len(caps_title(x)):]) if caps_title(x) else _p(x) for x in own]
    return ({"data": {"type": "doc", "content": content}} if content else None), res


GROUP_TITLE = re.compile(r"^(?:Классовые способности(?:: [а-яё ]+ \d+)?|Способности [а-яё]+ \(.*\)|Раса \(.*\)|Черты|Предыстория \(.*\)|Дары Мастера|Ещё счётчики):$")
CAPS_LINE = re.compile(r"^([^a-zа-яё]{2,}?) - ")


def is_group_title(p):
    """Заголовок группы, который сайт сам написал в файл LSS."""
    return bool(GROUP_TITLE.match(p.strip()))


def caps_title(p):
    """«БОЖЕСТВЕННЫЙ КАНАЛ: СИЯНИЕ РАССВЕТА - …» → название умения целиком; None — строка не нашего вида."""
    m = CAPS_LINE.match(p.strip())
    return m.group(1).strip() if m and re.search(r"[А-ЯЁA-Z]{2}", m.group(1)) else None


# ---------- страница ----------

def install(a):
    app, get_db = a.app, a.get_db
    from flask import abort, jsonify, render_template, request

    def hero(cid):
        ch = a.get_character(cid)
        if not a.sees_all(ch):
            abort(403)
        return ch

    def section(ch, limit=None):
        """Раздел героя после его галочек: (группы, свои строки) — для файла LSS и печатного листа."""
        return final(groups(ch, a.class_passport(ch)), load_picks(get_db(), ch["id"]), limit)

    @app.route("/character/<int:cid>/skills", methods=["GET", "POST"])
    @a.login_required
    def character_skills(cid):
        """«Умения для LSS и печати»: галочки, счётчики, свои строки; POST — запомнить выбор."""
        ch = hero(cid)
        if request.method == "POST":
            try:
                picks = json.loads(request.form.get("picks") or "")
            except ValueError:
                abort(400)
            save_picks(get_db(), cid, picks)
            return jsonify({"ok": True})
        picks = load_picks(get_db(), cid)
        return render_template("character_skills.html", ch=ch, groups=marked(groups(ch, a.class_passport(ch)), picks), picks=picks,
                               own_limit=OWN_LIMIT, lss_max=LSS_MAX)

    mod = sys.modules[__name__]
    mod.section = section
    a.lss_skills = mod
    return mod
