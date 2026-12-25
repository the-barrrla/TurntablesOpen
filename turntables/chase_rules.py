"""Осложнения погони: разбор строки и окно у игрока — общее для погони без поля (turntables/party_chase.py)
и на поле (turntables/vtt_chase.py).

В строке осложнения бывает спасбросок героя или проверка с вариантами. Они записаны действием строки (turntables/chase_tables.py),
а без него ищутся в тексте: «спасбросок Ловкости Сл 10», «Сила (Атлетика) или Ловкость (Акробатика) Сл 10».
Спасбросок открывается окном группового спасброска, проверка — окном «Мастер просит бросок»; из нескольких вариантов навыка
сайт берёт лучший для героя. Сл игроку не видна.

Осложнение получает не тот, кто бросал к20, а следующий по очереди (Руководство Мастера, с. 253). Инициативы у погони нет:
сайт запоминает, кто за кем ходил (seq — давно не ходивший впереди), и предлагает следующего; Мастер может выбрать другого.
"""
import json
import re

from . import rule_nums as RN
from . import speeds as S

AB_RX = re.compile(r"(спасбросок|проверк\w*)\s+(Силы|Ловкости|Телосложения|Интеллекта|Мудрости|Харизмы)[^С]*?Сл\s*(\d+)")
AB = {"Силы": "str", "Ловкости": "dex", "Телосложения": "con", "Интеллекта": "int", "Мудрости": "wis", "Харизмы": "cha"}
# проверка в осложнении: «Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 15» — варианты и Сл
CHECK_RX = re.compile(r":\s*([^:;]*?)\s+Сл\s*(\d+)")
OPTION_RX = re.compile(r"(Сила|Ловкость|Телосложение|Интеллект|Мудрость|Харизма)(?:\s*\(([^)]+)\))?")
AB_NOM = {"Сила": "str", "Ловкость": "dex", "Телосложение": "con", "Интеллект": "int", "Мудрость": "wis", "Харизма": "cha"}
AB_GEN = {v: k for k, v in AB.items()}


NONE = "Без осложнений."


def nums(ch):
    """Числа правил, с которыми погоня началась (turntables/rule_nums.py): идущую правка чисел не меняет."""
    return RN.unsnap(ch.get("nums"))


def free_dashes(con_mod, n=RN.BOOK):
    """Рывков без усталости."""
    return max(0, n["dash_free"] + con_mod)


def gait(ft, mode=""):
    """Чем участник может бежать: {"walk": 30, "fly": 60} → его скорости и та, что сейчас. Не ходит вовсе — самой быстрой."""
    ways = {k: int(ft[k]) for k in S.ORDER if (ft or {}).get(k)} or {"walk": 30}
    mode = mode if mode in ways else "walk" if "walk" in ways else max(ways, key=ways.get)
    return {"ways": ways, "mode": mode, "speed": ways[mode]}


def tired(ft, exh):
    """Скорость уставшего: с истощением 2 — вдвое меньше, с 5 — ноль (Книга игрока, с. 291). Делится так же, как в бою (speeds.reckon)."""
    exh = int(exh or 0)
    return 0 if exh >= 5 else int(ft) // 2 if exh >= 2 else int(ft)


def pace(r):
    """Сколько футов участник проходит за ход сейчас: его скорость с поправкой на истощение. «Рывок» — два таких шага."""
    return tired(r["speed"], r.get("exh"))


def take_mode(r, mode):
    """Сменить вид движения; нет такой скорости — False."""
    if mode not in (r.get("ways") or {}):
        return False
    r.update(gait(r["ways"], mode))
    return True


def modes(r):
    """Плитки скоростей участника; одна скорость (или погоня начата раньше) — выбирать не из чего."""
    ways = r.get("ways") or {}
    return [{"k": k, "name": S.NAMES[k], "icon": S.ICONS[k], "ft": tired(ways[k], r.get("exh")), "on": k == r.get("mode")} for k in S.ORDER if k in ways] if len(ways) > 1 else []


def _order(ch):
    """Номера участников по очереди: кто ходил давнее всех — первый."""
    ids = [r["id"] for r in ch["runners"]]
    seq = [i for i in ch.get("seq") or [] if i in ids]
    return seq + [i for i in ids if i not in seq]


def turn_done(ch, r):
    """Участник сходил: он уходит в конец очереди и кончает ход — пора бросать на осложнение."""
    ch["seq"] = [i for i in _order(ch) if i != r["id"]] + [r["id"]]
    ch["ask"] = {"id": r["id"], "name": r["name"]}


def next_id(ch, rid=None):
    """Кто ходит после участника rid (без rid — кто ходит следующим); выбывшие не в счёт. Больше никого — None."""
    ids = _order(ch)
    k = ids.index(rid) + 1 if rid in ids else 0
    live = {r["id"] for r in ch["runners"] if not r.get("out")}
    return next((i for i in ids[k:] + ids[:k] if i in live and i != rid), None)


def trouble(ch, r, roll, text, to=None):
    """Осложнение на к20 участника r: кому досталось. to — выбор Мастера, иначе следующий по очереди. text — None: пусто."""
    by_id = {x["id"]: x for x in ch["runners"]}
    hit = r if text is None else by_id.get(to) or by_id.get(next_id(ch, r["id"])) or r
    ch["last"] = {"rid": hit["id"], "who": hit["name"], "by": r["name"] if hit is not r else "", "roll": roll, "text": text or NONE,
                  "n": int((ch.get("last") or {}).get("n") or 0) + 1}
    ch["ask"] = None
    return hit


def tire(a, r, d=1, out=5):
    """Истощение бегущему: +1 или −1 уровень, у героя — сразу и в листе (там помнится, что оно от погони). На уровне out выбывает."""
    was = r.get("exh", 0)
    r["exh"] = max(0, min(6, was + d))
    key = r.get("key") or ""
    if r["exh"] != was and key.startswith("pc:") and key[3:].isdigit():
        st = a.load_char_state(int(key[3:]))
        a.tracker.chase_tire(st, d)
        a.save_char_state(int(key[3:]), st)
    if d > 0 and r["exh"] >= out:
        r["out"] = True


def tired_already(a, key):
    """Сколько истощения у героя было до погони."""
    return a.load_char_state(int(key[3:]))["exhaustion"] if (key or "").startswith("pc:") and key[3:].isdigit() else 0


def save_of(text):
    """Спасбросок в строке осложнения: (характеристика, Сл) или None."""
    m = AB_RX.search(text or "")
    if m and m.group(1).lower().startswith("спасбросок"):
        return AB[m.group(2)], int(m.group(3))
    return None


def check_options(text):
    """Проверка (не спасбросок) в строке осложнения: ([(характеристика, навык или None)], Сл) или None."""
    m = CHECK_RX.search(text or "")
    if not m or "спасбросок" in m.group(1).lower():
        return None
    opts = [(AB_NOM[a], s.strip() if s else None) for a, s in OPTION_RX.findall(m.group(1))]
    return (opts, int(m.group(2))) if opts else None


def ask_roll(a, cid, ch, kind, ref, dc, note, meta, plus=0):
    """Окно «Мастер просит бросок» у игрока героя (проверка навыка или характеристики) — Сл ему не видна.
    plus — прибавка к бонусу листа (владение инструментом вместо навыка)."""
    spec = a.roll_spec(ch, kind, ref)
    if not spec or not ch.get("owner_id"):
        return None
    db = a.get_db()
    rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, '', ?, ?, ?, 0, ?)",
                     (cid, spec[0], dc, note[:200], a.now(), json.dumps(meta, ensure_ascii=False))).lastrowid
    db.execute("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", (rid, ch["id"], spec[1] + plus))
    a.bump(cid)
    return spec[0]


def best_check(a, ch, opts):
    """Из вариантов «Сила (Атлетика) или Ловкость (Акробатика)» — тот, где у героя больше бонус: (вид, ссылка)."""
    skills = {s["name"].lower(): s["id"] for s in a.dnd_data.SKILLS}
    cand = [("skill", skills[sk.lower()]) if sk and sk.lower() in skills else ("ability", ab) for ab, sk in opts]
    return max(cand, key=lambda kr: (a.roll_spec(ch, *kr) or ("", -99))[1])


def open_for_player(a, cid, key, name, text, meta, label="Погоня", act=None):
    """Осложнение у героя (key «pc:ID») — окно у его игрока: (что открылось, номер спасброска). Открылось — «спасбросок
    Ловкости», «Акробатика» или None, если в строке нет ни спасбросков, ни проверок (или это не герой).
    act — действие строки: спасбросок с уроном и состоянием или проверка; без него бросок ищется в тексте."""
    if not (key or "").startswith("pc:") or not key[3:].isdigit():
        return None, None
    title, kind = f"Осложнение погони: {name}", (act or {}).get("t")
    if kind == "save":             # урон на костях Мастер впишет в самом спасброске, когда бросит
        dmg = act.get("dmg") or []
        gid, _ = a.group_save_create(cid, "", label, title, act["ab"], act["dc"], act.get("half"), [], "", act.get("cond") or "", [key], False,
                                     cond_opt=(act["rounds"], None, None) if act.get("cond") and act.get("rounds") else None,
                                     exh=act.get("exh") or 0, need=dmg)
        return "спасбросок " + AB_GEN[act["ab"]], gid
    sv = save_of(text) if kind != "check" else None
    if sv:
        gid, _ = a.group_save_create(cid, "", label, title, sv[0], sv[1], False, [], "", "", [key], False)
        return "спасбросок " + AB_GEN[sv[0]], gid
    names = {s["id"]: s["name"] for s in a.dnd_data.SKILLS}
    chk = ([(ab, names.get(sk)) for ab, sk in act["opts"]], act["dc"]) if kind == "check" else check_options(text)
    ch = a.get_character(int(key[3:])) if chk else None
    if ch:
        return ask_roll(a, cid, ch, *best_check(a, ch, chk[0]), chk[1], f"Осложнение погони: {text}", meta), None
    return None, None
