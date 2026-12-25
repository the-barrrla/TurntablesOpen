"""Ауры: герой в сознании — и рядом с ним легче всем своим: героям, НПС отряда, спутникам и призванным существам.

Откуда ауры: BOOK — книжные («Аура защиты» паладина и другие), fx.aura — часть механики «Аура» мастерской классов
(turntables/forge_rules.py). Что дают: прибавку к спасброскам, инициативе, КД и скорости, преимущество, сопротивление, иммунитет к
состояниям, добавку к урону оружием. Одноимённые ауры разных героев не складываются: действует большая.

Кто свой (ally): герои; НПС с отметкой «в отряде»; спутник, призванное существо и скакун героя; существо, чья фишка на поле — «союзник».
«Аура ненависти» (of) смотрит не на сторону, а на вид: нежить и исчадия, в том числе враги. Игроки видят её только на героях и их
спутниках (open): метка на враге или НПС выдала бы, кто он на самом деле.
Расстояние берётся с поля боя. Поля нет — его говорят кнопкой «Торин рядом» у меток (таблица aura_near), а пока не сказали, числа прежние и
рядом с ними подсказка «если не дальше 10 фт.»; добавку к урону сайт предлагает строкой, её выбирает тот, кто бьёт.

Запись: {key, name, ft, who: all | ally, save, save_ab, init, ac, speed, adv: [sv:*, ab:dex, sk:stealth…], resist: [виды урона, spell — урон
заклинаний], conds: [состояния], dice, dt, per, melee — к урону рукопашным оружием, of: [виды существ], stance — ключ облика, без которого ауры нет, rage — только в ярости, calc — хозяину она уже
посчитана в листе}. Кому: герой (словарь из load_characters) или mate(cid, ключ участника).
Подключение: install(app_module), SCHEMA — в init_db.
"""
import json
import re

from flask import abort, g, has_request_context, request

from turntables import combat_rules as CR, dnd_data as D, marks as M, multiclass as MC

A = None          # модуль app (install)
SCHEMA = """
CREATE TABLE IF NOT EXISTS aura_near (          -- поля боя нет: кто, по словам игроков, стоит рядом с хозяином ауры
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    target      TEXT NOT NULL,                  -- pc:1 | npc:2 | en:3
    owner       INTEGER NOT NULL,               -- герой с аурой
    PRIMARY KEY (campaign_id, target, owner)
);
"""


def _cha(c):
    return max(1, next(((a["score"] - 10) // 2 for a in c.get("abilities") or [] if a["id"] == "cha"), 0))


def _wide(c, lvl):
    return {"ft": MC.num(c, "paladin", "Аура защиты", "ft")}


# Книжные ауры: (класс, подкласс, умение, с какого уровня, что дают — по расчёту героя и уровню класса)
BOOK = [
    ("paladin", "", "Аура защиты", 6, lambda c, lvl: {**_wide(c, lvl), "save": _cha(c), "calc": 1}),
    ("paladin", "", "Аура храбрости", 10, lambda c, lvl: {**_wide(c, lvl), "conds": ["frightened"]}),
    ("paladin", "devotion", "Аура преданности", 7, lambda c, lvl: {**_wide(c, lvl), "conds": ["charmed"]}),
    ("paladin", "ancients", "Аура опеки", 7, lambda c, lvl: {**_wide(c, lvl), "resist": ["spell"]}),
    ("paladin", "watchers", "Аура стража", 7, lambda c, lvl: {**_wide(c, lvl), "init": c.get("prof_n") or 2, "calc": 1}),
    ("paladin", "glory", "Аура рвения", 7, lambda c, lvl: {"ft": 10 if lvl >= 18 else 5, "speed": 10, "who": "ally"}),
    ("paladin", "oathbreaker", "Аура ненависти", 7, lambda c, lvl: {**_wide(c, lvl), "melee": _cha(c), "of": ["undead", "fiend"], "calc": 1}),
    ("barbarian", "storm_herald", "Ограждающая буря", 10, lambda c, lvl: {
        "ft": 10, "who": "ally", "rage": 1,
        "resist": [t for k, t in (("desert", "fire"), ("sea", "lightning"), ("tundra", "cold")) if k in ((c.get("chosen") or {}).get("storm_env") or ())]}),
]


def book(calc):
    out = []
    for cid, sid, name, at, gift in BOOK:
        lvl = MC.sub_lv(calc, cid, sid, name)
        if lvl >= at:
            out.append({"key": f"{sid or cid}_{at}", "name": name, "who": "all", "src": name, **gift(calc, lvl)})
    return out


def specs(calc):
    return (((calc or {}).get("fx") or {}).get("aura") or []) + book(calc) if calc else []


# ---------------------------------------------------------------- кто рядом

def kept(name):
    """Память на один запрос: пока страница только читает, фишки не ходят и состояния не меняются."""
    return g.setdefault(name, {}) if has_request_context() and request.method == "GET" else {}


def _extra(ref):
    r = A.get_db().execute("SELECT extra FROM combatants WHERE id = ?", (ref,)).fetchone()
    return json.loads(r["extra"] or "{}") if r else {}


def ally(cid, key):
    """Свой ли отряду участник: ауры героев действуют только на своих."""
    kind, _, ref = key.partition(":")
    if kind == "pc":
        return True
    if not cid or not ref.isdigit() or kind not in ("npc", "en"):
        return False
    db = A.get_db()
    if kind == "npc":
        r = db.execute("SELECT companion FROM npcs WHERE id = ? AND campaign_id = ?", (ref, cid)).fetchone()
        mine = bool(r and r["companion"])
    else:
        ex = _extra(ref)
        if str(ex.get("owner") or "").startswith("pc:"):
            return True
        lead = db.execute("SELECT kind FROM combatants WHERE id = ?", (ex["rider"],)).fetchone() if ex.get("rider") else None          # скакун героя
        mine = bool(lead and lead["kind"] == "pc")
    t = db.execute("SELECT t.side FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?", (cid, key)).fetchone()
    return t["side"] == "ally" or mine and t["side"] != "enemy" if t else mine


KINDS = (("beast", ("beast", "звер")), ("fey", ("fey", "фея", "феи")), ("undead", ("undead", "нежить")), ("fiend", ("fiend", "исчади", "демон", "дьявол")))          # вид, вписанный словами


def kind(t, st=None):
    """Вид существа для аур с of: у готовых существ он записан, у своих врагов Мастера, спутников и НПС — по словам. Герой — в облике."""
    who, ref, db = *t["key"].split(":"), A.get_db()
    m = None
    if t.get("ch"):
        form = (st if st is not None else _state(t["ch"])).get("form")
        m = A.bestiary.get(form["ref"], db) if form and form.get("ref") else None
    elif who == "en":
        r = db.execute("SELECT monster, extra FROM combatants WHERE id = ?", (ref,)).fetchone()
        m = r and (r["monster"] and A.bestiary.get(r["monster"], db) or json.loads(r["extra"] or "{}").get("sb"))
    elif who == "npc":
        r = db.execute("SELECT data FROM npcs WHERE id = ?", (ref,)).fetchone()
        m = r and {"type": json.loads(r["data"] or "{}").get("race")}
    if not m or m.get("type_key"):
        return (m or {}).get("type_key") or ""
    text = f"{m.get('type') or ''} {m.get('meta') or ''}".lower()
    return next((k for k, words in KINDS if any(w in text for w in words)), "")


def mate(cid, key):
    """Участник боя или НПС — для функций этого модуля; None — ауры героев его не касаются: он не свой и не того вида. Герой — его словарь."""
    if key.startswith("pc:"):
        return next((c for c in A.load_characters("c.id = ? AND c.campaign_id = ?", (int(key[3:]), cid))), None) if key[3:].isdigit() else None
    mem = kept("aura_mates")
    if key not in mem:
        t = {"key": key, "cid": cid}
        rows = [s for p in owners(t) for s in specs(p["calc"])]
        t["ally"] = bool(rows) and ally(cid, key)
        t["open"] = t["ally"] and key.startswith("en:") and str(_extra(key[3:]).get("owner") or "").startswith("pc:")
        mem[key] = t if t["ally"] or any(s.get("of") and kind(t) in s["of"] for s in rows) else None
    return mem[key]


def target(x):
    """Герой или участник из mate() → {"key", "cid", "ch"}."""
    if not x or "calc" not in x:
        return x or None
    return {"key": f"pc:{x['id']}", "cid": x.get("campaign_id"), "ch": x}


def owners(t):
    """Герои кампании с аурами — один раз за запрос. Свой герой — тот, что передан: его лист могли только что изменить."""
    mem, cid, ch = g.setdefault("aura_owners", {}), t["cid"], t.get("ch")
    if cid not in mem:
        mem[cid] = []
        mem[cid] = [p for p in A.load_characters("c.campaign_id = ?", (cid,)) if specs(p["calc"])] if cid else []
    return ([ch] if ch and specs(ch["calc"]) else []) + [p for p in mem[cid] if not ch or p["id"] != ch["id"]]


def distance(cid, owner, key):
    """(футы или None, сказано ли это кнопкой «Рядом»)."""
    mem, k = kept("aura_ft"), (cid, owner, key)
    if k not in mem:
        try:
            ft = A.vtt_pair_ft(cid, f"pc:{owner}", key)
        except Exception:          # noqa: BLE001 — поле боя только уточняет: без него будет подсказка
            ft = None
        hand = ft is None and A.get_db().execute("SELECT 1 FROM aura_near WHERE campaign_id = ? AND target = ? AND owner = ?", (cid, key, owner)).fetchone() is not None
        mem[k] = (0 if hand else ft, hand)
    return mem[k]


def mate_ft(cid, owner, comp, key):
    """Радиус считается от призванного существа (пушки): (есть ли оно в бою, футы до ближайшего или None, сказано ли кнопкой)."""
    db, best_ft, hand = A.get_db(), None, False
    rows = db.execute("SELECT c.* FROM combatants c JOIN combats b ON b.id = c.combat_id WHERE b.campaign_id = ? AND c.kind = 'enemy' AND c.extra LIKE '%\"comp\"%'", (cid,)).fetchall()
    rows = [r for r in rows if (e := json.loads(r["extra"] or "{}")).get("owner") == f"pc:{owner}" and e.get("comp") == comp and A.defeated_info(r) is None]
    for r in rows:
        try:
            ft = 0 if key == f"en:{r['id']}" else A.vtt_pair_ft(cid, f"en:{r['id']}", key)
        except Exception:          # noqa: BLE001 — как в distance
            ft = None
        if ft is not None:
            best_ft = ft if best_ft is None else min(best_ft, ft)
    if rows and best_ft is None:
        hand = db.execute("SELECT 1 FROM aura_near WHERE campaign_id = ? AND target = ? AND owner = ?", (cid, key, owner)).fetchone() is not None
    return bool(rows), 0 if hand else best_ft, hand


def covered(cid, key):
    """Укрытие, которое у цели уже есть от умения и посчитано в КД и спасброске ЛОВ: 2 или 0."""
    x = mate(cid, key) if cid else None
    if not x:
        return 0
    st = _state(x) if "calc" in x else None
    own = 2 if any(m.get("sp") == "swarm_cover" for m in (st or {}).get("marks") or ()) else 0
    return max([own] + [r["s"]["cover"] for r in reaching(x, st) if r["sure"] and r["s"].get("cover")])


def rest_cover(cid, key, n):
    """Сколько добавляет укрытие поля сверх укрытия от умения: два укрытия не складываются, действует большее."""
    return max(0, n - covered(cid, key)) if n and isinstance(n, int) else n


def _state(p):
    mem = kept("aura_states")
    if p["id"] not in mem:
        mem[p["id"]] = A.load_char_state(p["id"])
    return mem[p["id"]]


def _out(p, st):
    """Хозяин ауры без сознания — ауры нет."""
    return A.tracker.current_hp(st, A.char_ctx(p)) == 0 or any(c["key"] == "unconscious" for c in st["conditions"])


def _lit(p, rows, st):
    """Записи rows, которые сейчас действуют: облик включён, ярость горит, хозяин в сознании."""
    if not rows or _out(p, st):
        return []
    on = {s["key"] for s in A.subclass_mech.active(p["calc"], st.get("marks"), f"pc:{p['id']}")}
    return [s for s in rows if (not s.get("stance") or s["stance"] in on) and (not s.get("rage") or (st.get("toggles") or {}).get("rage"))]


def field(p, st):
    """Ауры вокруг фишки героя на поле боя: [{"ft", "n": [названия]}], ближние первыми. Равные по радиусу — один круг."""
    out = {}
    for s in _lit(p, specs(p["calc"]), st) if p.get("status", "alive") == "alive" else ():
        if s["ft"] and not s.get("mate") and s["name"] not in out.setdefault(s["ft"], []):
            out[s["ft"]].append(s["name"])
    return [{"ft": ft, "n": out[ft]} for ft in sorted(out)]


def reaching(x, st=None):
    """Ауры, которые сейчас достают: [{"s": запись, "who": чья, "id", "me": своя ли, "pc": на героя ли, "sure": известно ли расстояние, "hand"}]."""
    t, out = target(x), []
    for p in owners(t) if t else ():
        me = t["key"] == f"pc:{p['id']}"
        if p.get("status", "alive") != "alive":
            continue
        rows = [s for s in specs(p["calc"]) if (s.get("who") != "ally" if me else kind(t, st) in s["of"] if s.get("of") else t.get("ally", True))]
        rows = _lit(p, rows, st if me and st is not None else _state(p)) if rows else []
        for s in [s for s in rows if s.get("mate")]:          # радиус — от пушки, а не от её хозяина
            there, ft, hand = mate_ft(t["cid"], p["id"], s["mate"], t["key"])
            if there and (ft is None or ft <= s["ft"]):
                out.append({"s": s, "who": p["name"], "id": p["id"], "me": me, "pc": bool(t.get("ch")), "sure": ft is not None, "hand": hand})
        rows = [s for s in rows if not s.get("mate")]
        ft, hand = (0, False) if me or not rows else distance(t["cid"], p["id"], t["key"])
        out += [{"s": s, "who": p["name"], "id": p["id"], "me": me, "pc": bool(t.get("ch")), "sure": ft is not None, "hand": hand} for s in rows if ft is None or ft <= s["ft"]]
    return out


# ---------------------------------------------------------------- числа и слова

def label(x):
    return x["s"]["name"] if x["me"] else f"{x['s']['name']} ({x['who']})" + (" сверх своей" if x.get("over") else "")


def near(x):
    return f"если {'вы ' if x['pc'] else ''}не дальше {x['s']['ft']} фт." + (f" {x['s']['center']}" if x["s"].get("center") else "")


def best(rows, what):
    """Большая из одноимённых аур: [(запись, число)]. Та, что точно достаёт, важнее той, про которую неизвестно. Своя книжная аура уже
    посчитана в листе (calc): чужая с тем же названием добавляет только разницу."""
    top, own = {}, {}
    for x in rows:
        n, name = x["s"].get(what), x["s"]["name"]
        if n and x["me"] and x["s"].get("calc"):
            own[name] = n
        elif n and (name not in top or (x["sure"], n) > (top[name][0]["sure"], top[name][1])):
            top[name] = (x, n)
    return [(dict(x, over=True), n - own[name]) if name in own else (x, n) for name, (x, n) in top.items() if n > own.get(name, 0)]


def plus(x, what, st=None):
    """Прибавка от аур, которые точно достают."""
    return sum(n for r, n in best(reaching(x, st), what) if r["sure"])


def rolls(rows, row, ability=None):
    """Строка «Проверок» (app.check_sheet), на месте: прибавки к спасброскам и инициативе, преимущество."""
    kind, _, ab = row["key"].partition(":")
    what = {"sv": "save", "init": "init", "ab": "check", "sk": "check"}.get(kind, "")
    of = ability if kind == "sk" else ab
    fits = [x for x in rows if what == "init" or not x["s"].get(what + "_ab") or of in x["s"][what + "_ab"]] if what else []
    for x, n in best(fits, what):
        if x["sure"]:
            row["parts"].append((label(x), n))
        else:
            row["notes"].append(f"{label(x)}: {n:+d}, {near(x)}")
    keys = {row["key"], f"{kind}:*"} | ({f"ab:{ability or 'dex'}", "ab:*"} if kind in ("sk", "init") else set())
    seen = set()
    for x in sorted(rows, key=lambda x: not x["sure"]):
        if keys & set(x["s"].get("adv") or ()) and x["s"]["name"] not in seen:
            seen.add(x["s"]["name"])
            if x["sure"]:
                row["adv"].append(label(x))
            else:
                row["notes"].append(f"{label(x)}: преимущество, {near(x)}")


def save(x, ab, st=None):
    """Спасбросок НПС или существа: что добавляют ауры — {"n", "parts", "adv", "notes"}; у героя всё это уже в «Проверках»."""
    row = {"key": f"sv:{ab}", "parts": [], "adv": [], "notes": []}
    rolls(reaching(x, st), row)
    return dict(row, n=sum(v for _, v in row["parts"]))


def hint(x, ab, st=None, full=False):
    """Строка к окну спасброска: ауры, про которые сайт не знает, достают ли, а у НПС и существ — и те, что уже посчитаны.
    Прибавку к броску герою предлагает «Можно добавить» (turntables/roll_extras.py); full — назвать и её: таблица Мастера."""
    hero, row = bool(x) and "calc" in x, {"key": f"sv:{ab}", "parts": [], "adv": [], "notes": []}
    rolls([dict(r, s={**r["s"], "save": 0}) if hero and not full else r for r in reaching(x, st)], row)
    return "; ".join(([] if hero else [f"{name} {n:+d}" for name, n in row["parts"]]) + row["notes"])


def creature_save(cid, key, mon, ab):
    """Бонус спасброска НПС или существа с аурами: (число или None — сайт его не знает, save())."""
    got = save(mate(cid, key), ab)
    return (A.bestiary.save_bonus(mon, ab) + got["n"] if mon else None), got


def death(ch):
    """Прибавки к спасброску от смерти: своя аура молчит — у героя 0 хитов."""
    return [{"label": f"{label(x)}, в {x['s']['ft']} фт.", "value": n, "opt": not x["sure"]}
            for x, n in best([x for x in reaching(ch) if not x["me"] and not x["s"].get("save_ab")], "save")]


def silent(ch):
    """Почему прибавки к спасброскам нет: хозяин ауры сам без сознания."""
    return [f"{s['name']} не действует: {p['name']} без сознания" for p in owners(target(ch)) if p["id"] != ch["id"] and p.get("status", "alive") == "alive"
            for s in specs(p["calc"]) if s.get("save") and not s.get("save_ab") and _out(p, _state(p))]


def armor(x, st=None):
    """(прибавка к КД, пояснение)."""
    rows = best(reaching(x, st), "ac")
    return (sum(n for r, n in rows if r["sure"]),
            "".join(f", {label(r)} {n:+d}" if r["sure"] else f"; ещё {n:+d}, {near(r)}: {label(r)}" for r, n in rows))


def armored(ac, x):
    """КД НПС или существа с аурами; у НПС это текст Мастера: «14 (кольчуга)» → «15 (кольчуга)»."""
    n = armor(x)[0]
    return ac + n if isinstance(ac, int) else re.sub(r"\d+", lambda m: str(int(m[0]) + n), str(ac), count=1)


def initiative(ch):
    """Прибавка к броску инициативы, как её показывает бой: расчёт листа и ауры, которые точно достают."""
    n = plus(ch, "init")
    return D.fmt_mod(CR.to_int(ch["calc"]["initiative"]) + n) if n else ch["calc"]["initiative"]


def defend(d, x, st=None):
    """Сопротивления от аур — в защиты цели (на месте): вид урона — как обычно, урон заклинаний — d["spell"]. Расстояние неизвестно —
    в d["maybe"]: Мастер увидит оговорку."""
    for r in reaching(x, st):
        kinds = set(r["s"].get("resist") or ())
        if kinds and not r["sure"]:
            d.setdefault("maybe", []).append((label(r), kinds, r["s"]["ft"]))
            continue
        for i in kinds - {"spell"}:
            d["res"]["all"].add(i)
            d["why"].setdefault(i, label(r))
        if "spell" in kinds:
            d.setdefault("spell", label(r))
    return d


def ward(x, key, st=None):
    """Аура, под которой состояние key не ложится: {"name", "sure", "near"} или None."""
    rows = [r for r in reaching(x, st) if key in (r["s"].get("conds") or ())]
    r = max(rows, key=lambda r: r["sure"], default=None)
    return {"name": label(r), "sure": r["sure"], "near": near(r)} if r else None


def guard(find):
    """Для tracker.Ctx: проверка состояния перед тем, как его наложить. find() — герой или mate(): считается, только когда понадобится."""
    return lambda key, st: ward(find(), key, st)


def turn_start(cid, row, key, st, name, notes):
    """Начало хода рядом с хозяином ауры: скорость до конца хода («Аура рвения»). True — состояние изменилось."""
    was = len(st.get("marks") or [])
    st["marks"] = [m for m in st.get("marks") or [] if m.get("sp") != "aura-speed"]
    got = best(reaching(mate(cid, key), st), "speed")
    for x, n in got:
        if x["sure"]:
            M.add(st, "other", f"{label(x)}: +{n} фт. к скорости", src=f"pc:{x['id']}", sp="aura-speed", go=f"walk:+{n}", same=False,
                  until={"who": f"cb:{row['id']}", "when": "end", "skip": 0})
        notes.append(f"«{label(x)}»: {name} — +{n} фт. к скорости до конца хода" + ("" if x["sure"] else f", {near(x)}") + ".")
    return was != len(st["marks"]) or any(x["sure"] for x, _ in got)


def chips(x, st, sure=False):
    """Чипы «что на мне действует» рядом с метками: только чужие ауры. sure — без тех, про которые неизвестно, достают ли.
    near у последнего — кнопки «Торин рядом» и «Торин далеко»: поля боя нет, расстояние говорят игроки."""
    seen, out, by_hand, hush = set(), [], {}, not (x or {}).get("open", True) and not A.is_admin()
    for r in sorted(reaching(x, st), key=lambda r: not r["sure"]):
        if r["me"] or sure and not r["sure"] or hush and r["s"].get("of"):
            continue
        if r["hand"] or not r["sure"]:
            by_hand[r["id"]] = {"id": r["id"], "name": r["who"], "on": r["hand"]}
        if r["s"]["name"] in seen:
            continue
        seen.add(r["s"]["name"])
        out.append({"id": "", "k": "aura", "label": f"{label(r)}: {gives(r['s'])}" + ("" if r["sure"] else f" ({near(r)})")})
    if by_hand:
        out[-1]["near"] = list(by_hand.values())
    return out


def with_hits(who, st):
    """Расчёт, где к добавкам «После попадания» прибавлены ауры рядом; у НПС и существ других добавок нет."""
    calc, more, rows = (who or {}).get("calc") or {}, {}, reaching(who, st)
    blows = best(rows, "melee")          # «Аура ненависти»: число, а не кость — крит его не удваивает
    for x in rows:
        s = x["s"]
        if s.get("dice") and (s["name"] not in more or x["sure"] and not more[s["name"]][0]["sure"]):
            more[s["name"]] = (x, s)
    if not more and not blows:
        return calc
    hits = [{"key": f"aura{x['id']}_{s['key']}", "name": label(x), "dice": s["dice"], "dt": s.get("dt") or "weapon", "per": s.get("per") or "turn", "when": "weapon",
             "cost": ("раз в ход" if s.get("per") != "hit" else "при каждом попадании") + ("" if x["sure"] else f"; {near(x)}"), "src": s.get("src") or s["name"]}
            for x, s in more.values()]
    hits += [{"key": f"aura{x['id']}_{x['s']['key']}", "name": label(x), "dice": str(n), "dt": "weapon", "per": "hit", "when": "melee", "once": True, "auto": x["sure"], "secret": not who.get("open", True),
              "cost": "при каждом попадании" + ("" if x["sure"] else f"; {near(x)}"), "src": x["s"].get("src") or x["s"]["name"]} for x, n in blows]
    fx = calc.get("fx") or {}
    return {**calc, "fx": {**fx, "on_hit": list(fx.get("on_hit") or []) + hits}}


SPELL = "урон заклинаний"


def gives(s):
    got = [s.get("save") and f"{s['save']:+d} к спасброскам" + (" " + ", ".join(A.subclass_mech.ABBR[k] for k in s["save_ab"]) if s.get("save_ab") else ""),
           s.get("check") and f"{s['check']:+d} к проверкам" + (" " + ", ".join(A.subclass_mech.ABBR[k] for k in s["check_ab"]) if s.get("check_ab") else ""),
           s.get("init") and f"{s['init']:+d} к инициативе", s.get("ac") and f"{s['ac']:+d} к КД",
           s.get("adv") and A.subclass_mech.rf_text(" ".join(f"adv:{k}" for k in s["adv"])),
           s.get("melee") and f"{s['melee']:+d} к урону рукопашным оружием",
           s.get("speed") and f"+{s['speed']} фт. к скорости тому, кто начал ход рядом",
           s.get("resist") and "сопротивление: " + ", ".join(CR.DTYPE_RU.get(i, SPELL) for i in s["resist"]),
           s.get("conds") and "иммунитет: " + ", ".join(D.CONDITIONS_BY_ID[k]["name"].lower() for k in s["conds"]),
           s.get("dice") and f"+{s['dice']} к урону оружием " + ("раз в ход" if s.get("per") != "hit" else "при каждом попадании")]
    return "; ".join(x for x in got if x)


def text(s):
    """Предпросмотр: что даёт аура."""
    return f"аура {s['ft']} фт., " + ("союзникам: " if s.get("who") == "ally" else "вам и союзникам: ") + gives(s)


def install(a):
    global A
    A = a

    @a.app.route("/campaign/<int:cid>/aura/near", methods=["POST"])
    @a.login_required
    def aura_near(cid):
        """Поля боя нет: «Торин рядом» и «Торин далеко» у меток аур. Говорит Мастер или хозяин того, на кого она действует."""
        c, key, owner = a.get_campaign(cid), request.form.get("who", ""), request.form.get("owner", type=int) or 0
        hero = next(iter(a.load_characters("c.id = ? AND c.campaign_id = ?", (owner, cid))), None)
        if not a.can_act_key(key, c):          # сначала право: иначе по ответу видно, нежить ли этот враг
            abort(403)
        if hero is None or not specs(hero["calc"]) or mate(cid, key) is None:
            abort(404)
        db = a.get_db()
        db.execute("DELETE FROM aura_near WHERE campaign_id = ? AND target = ? AND owner = ?", (cid, key, owner))
        if request.form.get("on") == "1":
            db.execute("DELETE FROM aura_near WHERE target LIKE 'en:%' AND CAST(substr(target, 4) AS INTEGER) NOT IN (SELECT id FROM combatants)")
            db.execute("INSERT INTO aura_near (campaign_id, target, owner) VALUES (?, ?, ?)", (cid, key, owner))
        a.bump(cid)
        db.commit()
        return {"ok": True}
