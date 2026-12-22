"""Осложнения погони: разбор строки и окно у игрока — общее для погони без поля (turntables/party_chase.py)
и на поле (turntables/vtt_chase.py).

В строке осложнения бывает спасбросок героя («спасбросок Ловкости Сл 10») или проверка с вариантами
(«Сила (Атлетика) или Ловкость (Акробатика) Сл 10»). Спасбросок открывается окном группового спасброска, проверка —
окном «Мастер просит бросок»; из нескольких вариантов навыка сайт берёт лучший для героя. Сл игроку не видна.
"""
import json
import re

AB_RX = re.compile(r"(спасбросок|проверк\w*)\s+(Силы|Ловкости|Телосложения|Интеллекта|Мудрости|Харизмы)[^С]*?Сл\s*(\d+)")
AB = {"Силы": "str", "Ловкости": "dex", "Телосложения": "con", "Интеллекта": "int", "Мудрости": "wis", "Харизмы": "cha"}
# проверка в осложнении: «Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 15» — варианты и Сл
CHECK_RX = re.compile(r":\s*([^:;]*?)\s+Сл\s*(\d+)")
OPTION_RX = re.compile(r"(Сила|Ловкость|Телосложение|Интеллект|Мудрость|Харизма)(?:\s*\(([^)]+)\))?")
AB_NOM = {"Сила": "str", "Ловкость": "dex", "Телосложение": "con", "Интеллект": "int", "Мудрость": "wis", "Харизма": "cha"}
AB_GEN = {v: k for k, v in AB.items()}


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
    spec = a.roll_spec(ch["calc"], kind, ref)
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
    return max(cand, key=lambda kr: (a.roll_spec(ch["calc"], *kr) or ("", -99))[1])


def open_for_player(a, cid, key, name, text, meta, label="Погоня"):
    """Осложнение у героя (key «pc:ID») — окно у его игрока. Что открылось («спасбросок Ловкости», «Ловкость (Акробатика)»)
    или None, если в строке нет ни спасбросков, ни проверок (или это не герой)."""
    if not (key or "").startswith("pc:") or not key[3:].isdigit():
        return None
    sv = save_of(text)
    if sv:
        a.group_save_create(cid, "", label, f"Осложнение погони: {name}", sv[0], sv[1], False, [], "", "", [key], False)
        return "спасбросок " + AB_GEN[sv[0]]
    chk = check_options(text)
    if chk:
        ch = a.get_character(int(key[3:]))
        if ch:
            return ask_roll(a, cid, ch, *best_check(a, ch, chk[0]), chk[1], f"Осложнение погони: {text}", meta)
    return None
