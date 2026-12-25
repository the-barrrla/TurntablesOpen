"""Пройденные уровни: герой начинает не с 1 уровня, и за каждый прожитый уровень ему положено то же, что при повышении.

Повышения характеристик. У каждого класса — свои уровни (4, 8, 12…; воин ещё 6 и 14, плут — 10), считаются по уровню этого
класса. Выбор каждого уровня записан в characters.data:
  asi_picks = {"fighter:4": {"m": "2", "a": ["str"]}, "fighter:6": {"m": "11", "a": ["str", "con"]},
               "fighter:8": {"m": "feat", "f": "sentinel"}, "rogue:4": {"m": "old"}}
  "2" — +2 к одной характеристике, "11" — +1 к двум, "feat" — черта, "old" — учтено раньше: прибавки и черты у героя уже есть.
Сами прибавки лежат там же, где всегда: в abilities_extra и feats. Поэтому итоги, печать и выгрузка их видят и ничего не
складывается дважды, а запись нужна, чтобы знать, какой уровень уже использован. «Прочее» в редакторе — abilities_extra без записанного.
Ключа asi_picks нет (герои до появления раздела, загрузка из LSS) — все пройденные уровни считаются учтёнными раньше.

Хиты: hp_rolls {"2": 7} — что выпало на кости класса, который рос на этом уровне героя; пусто — среднее.

То же для браузера — static/passed-levels.js. Проверка — tests/test_passed_levels.py.
"""
from collections import Counter

from turntables import multiclass

PLUS2, PLUS11, FEAT, OLD = "2", "11", "feat", "old"
CAP = 20                        # повышение не поднимает характеристику выше


def _D():
    from turntables import dnd_data
    return dnd_data


def key_of(cls_id, level):
    return f"{cls_id}:{level}"


def slots(data):
    """Повышения характеристик на пройденных уровнях по порядку уровней героя: [{"key", "cls", "level" — класса, "hero" — героя}]."""
    from turntables import classes_data
    have, out = Counter(), []
    for hero, cid in enumerate(multiclass.full_path(data), 1):
        have[cid] += 1
        if have[cid] in classes_data.asi_levels(cid):
            out.append({"key": key_of(cid, have[cid]), "cls": cid, "level": have[cid], "hero": hero})
    return out


def pick_of(raw):
    """Запись о выборе в чистом виде или None. Недоделанная («+1 к двум», выбрана одна) остаётся: её прибавка уже в характеристиках."""
    if not isinstance(raw, dict):
        return None
    D, m = _D(), raw.get("m")
    if m == OLD:
        return {"m": OLD}
    if m == FEAT:
        return {"m": FEAT, "f": raw["f"]} if isinstance(raw.get("f"), str) and raw["f"] in D.FEATS_BY_ID else None
    if m in (PLUS2, PLUS11):
        got = list(dict.fromkeys(a for a in raw.get("a") or [] if a in D.ABILITY_IDS))[:1 if m == PLUS2 else 2]
        return {"m": m, "a": got} if got else None
    return None


def gain(pick):
    """Прибавки этой записи: {"str": 2}."""
    n = 2 if pick["m"] == PLUS2 else 1
    return {a: n for a in pick.get("a") or []}


def done(pick):
    return bool(pick) and len(pick.get("a") or []) == {PLUS2: 1, PLUS11: 2}.get(pick["m"], 0)


def _take_back(out, pick):
    """Уровня больше нет (класс или уровень сменили) — его прибавка и черта уходят вместе с ним."""
    for a, n in gain(pick).items():
        out["abilities_extra"][a] = out["abilities_extra"].get(a, 0) - n
    if pick["m"] == FEAT and pick["f"] in out["feats"]:
        at = len(out["feats"]) - 1 - out["feats"][::-1].index(pick["f"])
        out["feats"] = out["feats"][:at] + out["feats"][at + 1:]


def clean(raw, out):
    """asi_picks и hp_rolls из присланного листа raw в очищенный out (классы, черты и прибавки в нём уже чистые)."""
    rows, got = slots(out), raw.get("asi_picks")
    if not isinstance(got, dict):
        out["asi_picks"] = {r["key"]: {"m": OLD} for r in rows}
    else:
        picks, feats, mine = {k: pick_of(v) for k, v in got.items()}, Counter(out["feats"]), {}
        for r in rows:
            p = picks.get(r["key"])
            if p is None or p["m"] == FEAT and not feats[p["f"]]:       # черту убрали — уровень снова свободен
                continue
            if p["m"] == FEAT:
                feats[p["f"]] -= 1
            mine[r["key"]] = p
        for k, p in picks.items():
            if p is not None and k not in {r["key"] for r in rows}:
                _take_back(out, p)
        out["asi_picks"] = mine
    dice = hit_dice(out)
    out["hp_rolls"] = {k: min(v, dice.get(int(k), v)) for k, v in (out.get("hp_rolls") or {}).items()}
    return out


def settled(data):
    """asi_picks героя, у которого их ещё нет: всё пройденное учтено раньше. Есть — как есть (копия)."""
    got = data.get("asi_picks")
    return dict(got) if isinstance(got, dict) else {r["key"]: {"m": OLD} for r in slots(data)}


def open_slots(data):
    """Уровни, на которых повышение ещё не выбрано или выбрано не до конца."""
    got = data.get("asi_picks")
    return [r for r in slots(data) if not done(got.get(r["key"]))] if isinstance(got, dict) else []


def adopt(data, was):
    """Лист пришёл со стороны (обновление из LSS): за какой уровень что взято, файл не говорит. Новые уровни и те, чья черта ушла, —
    учтены раньше; то, что герой не выбрал и до этого, остаётся невыбранным."""
    owed = {r["key"] for r in open_slots(was)}
    data["asi_picks"] = {**settled(data), **{r["key"]: {"m": OLD} for r in open_slots(data) if r["key"] not in owed}}
    return data


def spent(data, cls_id, level):
    """Уровень ушёл в характеристики: черту на нём уже не взять."""
    p = (data.get("asi_picks") or {}).get(key_of(cls_id, level)) or {}
    return p.get("m") in (PLUS2, PLUS11)


def level_feats(data):
    """Черты, взятые вместо повышения характеристик и записанные за своим уровнем."""
    have, out = Counter(data.get("feats") or []), []
    for r in slots(data):
        p = (data.get("asi_picks") or {}).get(r["key"]) or {}
        if p.get("m") == FEAT and have[p.get("f")]:
            have[p["f"]] -= 1
            out.append(p["f"])
    return out


def recorded(data):
    """Сколько к каждой характеристике добавили записанные повышения: {"str": 3}."""
    out = Counter()
    for r in slots(data):
        out.update(gain((data.get("asi_picks") or {}).get(r["key"]) or {"m": OLD}))
    return dict(out)


def where(rows, multi):
    """Уровни словами: «4 и 6 уровни» у одного класса, «воин 4, плут 4» у нескольких."""
    if multi:
        return ", ".join(f"{_D().CLASSES_BY_ID[r['cls']]['name'].lower()} {r['level']}" for r in rows)
    nums = [str(r["level"]) for r in rows]
    return (", ".join(nums[:-1]) + " и " if len(nums) > 1 else "") + nums[-1] + (" уровни" if len(nums) > 1 else " уровень")


# ---------------------------------------------------------------- хиты
def hit_dice(data):
    """{уровень героя: кость хитов класса, который на нём рос}. Класса, которого сайт не знает (свой класс убрали), здесь нет."""
    known = _D().CLASSES_BY_ID
    return {lv: known[cid]["hit_die"] for lv, cid in enumerate(multiclass.full_path(data), 1) if cid in known}


def no_roll(data):
    """Уровни героя (со второго), за которые бросок не вписан; свой максимум хитов вписан целиком — пусто."""
    if _D()._int(data.get("hp_max"), 0, 0, 999):
        return []
    rolls = data.get("hp_rolls") if isinstance(data.get("hp_rolls"), dict) else {}
    return [lv for lv in hit_dice(data) if lv > 1 and not rolls.get(str(lv))]


def by_campaign(data, was, mode):
    """Лист сохраняет игрок: в кампании, где хиты берут по среднему, новых бросков нет (прежние остаются как были)."""
    if mode == "avg":
        old = (was or {}).get("hp_rolls") or {}
        data["hp_rolls"] = {k: v for k, v in data["hp_rolls"].items() if old.get(k) == v}


def spans(levels):
    """[2, 3, 4, 7] → «2–4, 7»."""
    out = []
    for n in levels:
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(f"{a}–{b}" if b > a else str(a) for a, b in out)
