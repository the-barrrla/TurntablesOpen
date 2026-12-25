"""Заклинания существ: особенности «Использование заклинаний» и «Врождённое колдовство» из статблока → заклинания в бою.

В бестиарии (SRD) список стоит отдельной особенностью сразу за заголовком: «Заговоры (неограниченно)»: «…; 1 уровень
(4 ячейки): …» или «Неограниченно»: «… 3/день каждое: … 1/день каждое: …». У мефитов — «Врождённое колдовство (1/день)»
с самим заклинанием в тексте. Свой враг пишет всё одной строкой (заготовка в форме): «Использование заклинаний: …
(Сл спасброска от заклинания 13, +5 к попаданию атаками заклинаниями). Заговоры (неограниченно): огненный снаряд, свет;
1 уровень (4 ячейки): волшебная стрела, щит».

Заклинания узнаются по справочнику сайта (английское имя в [скобках] или русское название, свои заклинания Мастера
тоже). В окне «Действие» враг накладывает их как герой: Сл и бонус атаки — из статблока, числа заклинания —
проверенные Мастером, ячейки тратятся из `slots_used` состояния врага, «N/день» — счётчиком в его `resources`."""
import re

from turntables import dnd_data as D

HEAD_RX = re.compile(r"использование заклинаний|колдовство", re.I)
GROUP_RX = re.compile(
    r"(?P<cantrip>заговоры\s*\([^)]*\))"
    r"|(?P<lvl>[1-9])\s*(?:-?(?:й|го|ый)\s*)?(?:уровень|уровня|круг|круга)\s*\((?P<n>\d+)\s*яче\w*\)"
    r"|(?P<day>[1-9])\s*(?:/\s*день|раза? в день)(?:\s+кажд\w*)?"
    r"|(?P<will>неограниченно|по желанию)", re.I)
ABIL = {"сила": "str", "ловкость": "dex", "телосложение": "con", "интеллект": "int", "мудрость": "wis", "харизма": "cha"}
AB_RU = {v: k.capitalize() for k, v in ABIL.items()}
_INDEX = {"src": None, "by": {}}


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower().replace("ё", "е")).strip(" .:;*")


def _index():
    """{имя по-русски / по-английски: id} по текущему справочнику (свои заклинания Мастера меняют его на лету)."""
    if _INDEX["src"] is not D.SPELLS_BY_ID:
        by = {}
        for sid, sp in D.SPELLS_BY_ID.items():
            for n in [sp.get("name"), sp.get("en")] + list(sp.get("aliases") or []):
                if n:
                    by.setdefault(_norm(n), sid)
        _INDEX.update(src=D.SPELLS_BY_ID, by=by)
    return _INDEX["by"]


def find_spell(text):
    """«огненный шар [fireball]», «Огненный шар*», «призыв элементаля (только воздушный)» → id или None."""
    by = _index()
    m = re.search(r"\[([^\]]+)\]", text or "")
    if m and _norm(m.group(1)) in by:
        return by[_norm(m.group(1))]
    name = _norm(re.sub(r"\[[^\]]*\]|\([^)]*\)", "", text or ""))
    return by.get(name)


def spell_blocks(mon):
    """Блоки колдовства существа: [(заголовок, текст)] — заголовок и идущие за ним особенности-списки.
    В Monster Manual колдовство — особенность, в сборниках после 2021 года — действие (иногда бонусное)."""
    out = []
    for part in ("traits", "actions", "bonus"):
        rows = (mon or {}).get(part) or []
        for i, t in enumerate(rows):
            if not HEAD_RX.search(t.get("n") or "") or part != "traits" and not is_list(rows, i):
                continue
            parts = [t.get("l") or t.get("d") or ""]
            for nxt in rows[i + 1:]:
                if not GROUP_RX.match((nxt.get("n") or "").strip()):
                    break
                parts.append(f"{nxt['n']}: {nxt.get('l') or nxt.get('d') or ''}")
            out.append((t.get("n") or "", " ".join(parts)))
    return out


def is_list(rows, i):
    """Строка i — часть списка заклинаний: заголовок, за которым идёт «Неограниченно» / «1/день каждое», или сама такая группа."""
    head = lambda k: 0 <= k < len(rows) and bool(HEAD_RX.search(rows[k].get("n") or ""))
    group = lambda k: 0 <= k < len(rows) and bool(GROUP_RX.fullmatch((rows[k].get("n") or "").strip()))
    return head(i) and group(i + 1) or group(i)


def suggest(name):
    """Похожее название из справочника для опечатки: «огненый шар» → «Огненный шар»."""
    import difflib
    by = _index()
    key = _norm(name)
    hit = difflib.get_close_matches(key, list(by), n=1, cutoff=0.8) or \
        [k for k in by if sorted(k.split()) == sorted(key.split())][:1]          # «защита от добра и зла» — слова в другом порядке
    return D.SPELLS_BY_ID[by[hit[0]]]["name"] if hit else ""


def parse(mon):
    """Колдовство существа → {"ability", "dc", "attack", "mod", "level", "slots": {круг: ячеек}, "spells": [...], "unknown": [...]}
    или None. Заклинание: {"id", "name", "level", "use": "will" | "slot" | "day", "per_day"}; unknown — названия из
    списков, которых нет в справочнике (подсказка в форме своего врага). Блоков может быть два: «Использование
    заклинаний» и «Врождённое колдовство» — Сл и бонус берутся из первого, где они есть; mod — модификатор характеристики
    того блока, где стоит «Контрзаклинание» (к его проверке он и прибавляется), а без него — первого блока."""
    blocks = spell_blocks(mon)
    if not blocks:
        return None
    out = {"ability": "", "dc": None, "attack": "", "level": 0, "slots": {}, "spells": [], "unknown": []}
    seen = set()
    cur = {"mod": None, "cs": None, "all": []}          # модификатор характеристики блока; cs — блока с «Контрзаклинанием»

    def items(chunk):
        for item in re.split(r"[,;]", chunk):
            item = item.strip(" .:")
            parts = [x.strip(" .:") for x in item.split(" и ")]
            if item.count("[") > 1 or (" и " in item and not find_spell(item) and any(find_spell(x) for x in parts)):
                yield from parts         # «маскировка [disguise self] и невидимость [invisibility]», «тьма и свет»
            elif item:
                yield item               # «защита от добра и зла» — одно название

    def add(chunk, use, level=0, per_day=0, report=True):
        for item in items(chunk):
            if not item:
                continue
            sid = find_spell(item)
            if not sid:
                bare = _norm(re.sub(r"\[[^\]]*\]|\([^)]*\)", "", item))
                if report and bare and len(bare.split()) <= 5 and "заклинани" not in bare and bare not in out["unknown"]:
                    out["unknown"].append(bare)
                continue
            if sid in seen:
                continue
            seen.add(sid)
            if sid == "counterspell":
                cur["cs"] = cur["mod"]
            sp = D.SPELLS_BY_ID[sid]
            out["spells"].append({"id": sid, "name": sp["name"], "level": sp["level"],
                                  "use": "will" if use == "slot" and sp["level"] == 0 else use, "per_day": per_day})

    for head, text in blocks:
        ab = re.search(r"характеристикой\s+(?:\w+\s+){0,2}является\s+(\w+)", text, re.I)
        dc = re.search(r"Сл\s+спасброска\s+от\s+заклинани\w*\s*(\d+)", text, re.I)
        atk = re.search(r"([+−-]\s?\d+)\s+к\s+попаданию\s+атак\w*\s+заклинани", text, re.I)
        lvl = re.search(r"заклинателем\s+(\d+)", text, re.I)
        if not out["ability"] and ab:
            out["ability"] = ABIL.get(ab.group(1).lower(), "")
        if out["dc"] is None and dc:
            out["dc"] = int(dc.group(1))
        if not out["attack"] and atk:
            out["attack"] = re.sub(r"\s", "", atk.group(1)).replace("−", "-")
        if not out["level"] and lvl:
            out["level"] = int(lvl.group(1))
        cur["mod"] = caster_mod(mon, ABIL.get(ab.group(1).lower(), "") if ab else "",
                                int(re.sub(r"\s", "", atk.group(1)).replace("−", "-")) if atk else None, int(dc.group(1)) if dc else None)
        cur["all"].append(cur["mod"])
        heads = list(GROUP_RX.finditer(text))
        head_day = re.search(r"\((\d)\s*/\s*день\)", head)
        if head_day:                     # «Врождённое колдовство (1/день)»: заклинание прямо в тексте, обычно с [английским]
            add(text[:heads[0].start()] if heads else text, "day", per_day=int(head_day.group(1)), report=False)
        for k, g in enumerate(heads):
            chunk = text[g.end():heads[k + 1].start() if k + 1 < len(heads) else len(text)]
            if g.group("lvl"):
                out["slots"][int(g.group("lvl"))] = int(g.group("n"))
                add(chunk, "slot", int(g.group("lvl")))
            elif g.group("day"):
                add(chunk, "day", per_day=int(g.group("day")))
            else:      # «может неограниченно накладывать заклинания …» в тексте заголовка — без двоеточия, не жалуемся на слова
                add(chunk, "will", report=bool(g.group("cantrip")) or text[g.end():].lstrip().startswith(":"))
    if out["attack"] and not out["attack"].startswith(("+", "-")):
        out["attack"] = "+" + out["attack"]
    if not out["spells"] and not out["unknown"]:
        return None
    out["mod"] = cur["cs"] if cur["cs"] is not None else next((m for m in cur["all"] if m is not None), 0)
    return out


def caster_mod(mon, ability, attack, dc):
    """Модификатор базовой характеристики заклинателя — его прибавляют к проверке «Контрзаклинания». Характеристика названа
    в блоке колдовства — по её значению; свой враг без неё — из бонуса атаки заклинаниями или Сл минус бонус мастерства."""
    ab = (mon or {}).get("ab") or []
    if ability and len(ab) == 6:
        return D.mod(ab[list(ABIL.values()).index(ability)])
    cr = (mon or {}).get("cr_n") or 0
    pb = (mon or {}).get("pb") or 2 + max(0, (int(-(-cr // 1)) - 1) // 4)
    if attack is not None:
        return attack - pb
    return dc - 8 - pb if dc is not None else None


def cast_info(ms, st):
    """Заклинания существа для окна «Действие»: (список как у героя, ячейки [{level, max, used}], spell_attack).
    st — состояние врага в бою (tracker.normalize): ячейки — slots_used, «N/день» — resources с ключом msp:<id>."""
    used = (st or {}).get("slots_used") or {}
    res = {r.get("key"): r for r in (st or {}).get("resources") or []}
    slots = [{"level": lv, "max": n, "used": min(n, int(used.get(str(lv), 0)))} for lv, n in sorted(ms["slots"].items())]
    spells = []
    for s in ms["spells"]:
        sp = D.SPELLS_BY_ID.get(s["id"]) or {}
        item = {"id": s["id"], "name": s["name"], "level": s["level"], "concentration": sp.get("concentration", False),
                "time": sp.get("time") or "", "duration": sp.get("duration") or "", "castable": True, "mon": dict(s), "ways": []}
        if s["use"] == "day":
            r = res.get(f"msp:{s['id']}")
            left = r["cur"] if r else s["per_day"]
            item["mon"]["left"] = left
            item["ways"] = [{"id": "free", "slot": "", "res": "", "n": 1, "cur": left,
                             "text": f"{s['per_day']}/день — осталось {left} из {s['per_day']}"}]
            item["note"] = f"{s['per_day']}/день, осталось {left}"
        elif s["use"] == "will" or not s["level"]:
            item["ways"] = [{"id": "free", "slot": "", "res": "", "n": 1, "cur": None, "text": "неограниченно"}]
            item["note"] = "заговор" if not s["level"] else "неограниченно"
        else:
            free = sum(x["max"] - x["used"] for x in slots if x["level"] >= s["level"])
            item["note"] = f"{s['level']} круг, свободно ячеек: {free}"          # ячейки этого круга и выше — как у героя
        spells.append(item)
    sa = {"ability": AB_RU.get(ms["ability"], ""), "dc": ms["dc"], "attack": ms["attack"]} if (ms["dc"] or ms["attack"]) else None
    return spells, slots, sa


def spend_day(st, sp):
    """Трата «N/день» у врага: (подпись траты, None) или (None, текст ошибки)."""
    m, key = sp["mon"], f"msp:{sp['id']}"
    r = next((x for x in st["resources"] if x.get("key") == key), None)
    if r is None:
        r = {"key": key, "name": f"{sp['name']} ({m['per_day']}/день)", "max": m["per_day"], "cur": m["per_day"], "reset": "long"}
        st["resources"].append(r)
    if r["cur"] < 1:
        return None, f"«{sp['name']}»: {m['per_day']}/день — на сегодня всё."
    r["cur"] -= 1
    return f"«{sp['name']}» {m['per_day']}/день (осталось {r['cur']})", None


def form_report(traits_text):
    """Проверка строки колдовства в форме своего врага: что сайт узнал (для подсказки под полем «Особенности»)."""
    traits = []
    for line in (traits_text or "").splitlines():
        n, _, l = line.partition(":")
        if l.strip():
            traits.append({"n": n.strip(), "l": l.strip()})
    ms = parse({"traits": traits})
    if not ms:
        return None
    return {"spells": [{"name": s["name"], "level": s["level"], "use": s["use"], "per_day": s["per_day"]} for s in ms["spells"]],
            "unknown": [{"name": u, "maybe": suggest(u)} for u in ms["unknown"]], "dc": ms["dc"], "attack": ms["attack"], "ability": ms["ability"], "slots": ms["slots"]}


def install(a):
    """Проверка строки колдовства в форме своего врага: POST /bestiary/spells-check (traits) → что узнано (static/mon-spells.js).
    Подключение: из turntables/monsters_plus.py."""
    from flask import jsonify, request

    @a.app.route("/bestiary/spells-check", methods=["POST"])
    @a.admin_required
    def bestiary_spells_check():
        return jsonify(form_report(request.form.get("traits", "")[:20000]) or {})
