"""Статистика кампании: урон, криты, броски к20, меткость, спасброски от смерти, ячейки
и частые заклинания, добыча, опыт и новые уровни, шуточные звания — по всей кампании и по одной сессии, по каждому
герою; сессии рядом и летопись отряда (время за столом, время в мире, бои, отдых, уровни). Для рекапа.

Сайт ничего не бросает и не выдумывает: считается только то, что уже записано.
  · combat_events (окно «Действие» в бою) — нанесённый урон, лечение, криты, поверженные враги, лучший удар;
  · строки лога (log_entries) — полученный урон, падения до 0 хитов, спасброски от смерти, заклинания, ячейки из
    записей действий и реакций, значения к20 из окон бросков (проверка с листа, бросок атаки, концентрация, повторный
    спасбросок, инициатива), попадания и промахи окна броска атаки, добыча (найдено, взято героем), опыт, новые
    уровни, отдых отряда;
  · сессии (sessions) — время начала и конца за столом и в мире.
Отменённые действия не считаются. Если лог сессии очищен, по ней остаётся только то, что есть в combat_events.

Страницу видят все участники кампании, поэтому в ней нет ничего, чего игроки не знают: только герои (ни врагов,
ни НПС), из строк «только Мастеру» берётся одно — число на к20 в броске атаки героя и попал ли он (без КД и итога:
«попадание» и «промах» игрок и так видит в окне броска), заметки и броски по просьбе Мастера не читаются. Строки,
которые видит только владелец героя (ячейки, отмеченные на листе, кости хитов), тоже не читаются. Числа урона по врагам игрок видит, только если Мастер показывает хиты врагов
числами (как в «Итогах боя»): иначе по ним можно было бы сложить хиты врага.

Подключение: install(app_module) в конце app.py. Своих таблиц нет.
"""
import re
from datetime import datetime

from flask import abort, render_template, request, url_for

from turntables import dnd_data as D
from turntables import multiclass
from turntables import world_calendar as wcal

MIN_ROLLS = 5                 # меньше бросков — среднее по к20 не сравниваем
MIN_ATTACKS = 5               # меньше бросков атаки — меткость не сравниваем
MAX_TABLE_MIN = 24 * 60       # сессия «за столом» дольше суток — её забыли закончить: время не показываем
ATTACK_D20 = re.compile(r"\): к20 (\d+)(?: и (\d+) → (\d+))? ")
CHECK_D20 = re.compile(r" — к20: (\d+)(?: и (\d+) → (\d+))?")
DEATH = re.compile(r": спасбросок от смерти(?: —|,) выпало (\d+)")   # «, выпало» — с 18.11.2026, «— выпало» — в старых логах
SAVE_D20 = re.compile(r": выпало (\d+), итог ")
TAKEN = re.compile(r": получает (\d+) урона")
SPELL_END = re.compile(r" \(| · |, (?:действием|бонусным действием|реакцией)\b| → |; | — | \+ ")
SPELLS = {sp["name"].casefold(): sp for sp in D.SPELLS}
VERDICT = re.compile(r" — (критическое попадание|попадание|промах)(?:;|$)")
SLOT = re.compile(r"(?:ячейка|разбирает ячейку) (\d) круга")                  # «(ячейка 3 круга)» в действии и реакции; «Источник магии — ячейка 3 круга»
PACT = re.compile(r"ячейка договора \((\d) круг\)")
ITEM = re.compile(r"«([^»]*)»(?: ×(\d+))?")
GAIN = re.compile(r"\+(\d+) (пм|зм|эм|см|мм)(?![а-яё])")
COIN = re.compile(r"(?<![\d+−-])(\d+) (пм|зм|эм|см|мм)(?![а-яё])")
CP = {"пм": 1000, "зм": 100, "эм": 50, "см": 10, "мм": 1}
LEVEL = re.compile(r"⬆ (.+?): (\d+) уровень — ")
XP = re.compile(r"✦ Опыт: \+([\d\s]+) каждому — (.+)$")


def _ts(s):
    try:
        return datetime.strptime(s or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def blank():
    """Пустой счёт героя за одну сессию."""
    return {"dealt": 0, "hits": 0, "friendly": 0, "taken_ev": 0, "taken_log": 0, "healed": 0, "crits": 0, "kills": 0,
            "best": None, "downs": 0, "d20": [], "death": {"n": 0, "ok": 0, "fail": 0, "nat20": 0, "nat1": 0}, "spells": {},
            "atk": 0, "atk_hit": 0, "slots": {}, "loot": 0, "xp": 0, "levels": []}


def party_blank():
    """Пустой счёт отряда за одну сессию: найденная добыча, отдых, начисления опыта."""
    return {"found": 0, "found_cp": 0, "short": 0, "long": 0, "xp": []}


def items_of(text):
    """Предметы записи о добыче: [(название, сколько)] из «Длинный лук» ×3, «Свеча»."""
    return [(name, int(n or 1)) for name, n in ITEM.findall(text)]


def coins_of(text, rx=COIN):
    """Монеты в записи (вне «названий») → медные. rx=GAIN — только прибавленные («+3 зм»)."""
    return sum(int(n) * CP[w] for n, w in rx.findall(ITEM.sub("", text)))


def money(cp):
    """Медные → «1 250 зм», «3 зм 5 см»: от 10 зм — целыми золотыми."""
    cp = int(cp)
    if cp >= 1000:
        return f"{round(cp / 100):,} зм".replace(",", "\u00a0")
    gp, rest = divmod(cp, 100)
    sp, c = divmod(rest, 10)
    return " ".join(f"{n} {w}" for n, w in ((gp, "зм"), (sp, "см"), (c, "мм")) if n) or "0 мм"


def plural(n, one, few, many):
    n = abs(int(n))
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def spaced(n):
    return f"{int(n):,}".replace(",", "\u00a0")


def hours_text(minutes):
    """Минуты за столом → «3 ч 20 мин», «45 мин»."""
    h, m = divmod(int(minutes), 60)
    return (f"{h} ч" if h else "") + (" " if h and m else "") + (f"{m} мин" if m or not h else "")


def slots_text(slots):
    """{1: 4, 2: 2} → «1 круга × 4, 2 круга × 2»."""
    return ", ".join(f"{k} круга" + (f" × {v}" if v > 1 else "") for k, v in sorted(slots.items()))


def d20_of(m):
    """Учтённое значение кости из записи «14» или «14 и 7 → 14» (преимущество и помеха)."""
    v = int(m.group(3) or m.group(1))
    return v if 1 <= v <= 20 else None


def spell_of(rest):
    """Заклинание в начале записи действия («Огненный шар (ячейка 3 круга), действием → …») или None."""
    return SPELLS.get(SPELL_END.split(rest, 1)[0].strip().casefold())


def read_log(rows, heroes, bucket, party=None):
    """Строки лога по порядку → счёт героев. rows — все строки кампании (и «только Мастеру»); bucket(герой, сессия)
    отдаёт счёт героя, party(сессия) — счёт отряда (добыча, отдых, опыт). Возвращает отменённые записи действий
    [(время, текст)] — по ним отсеиваются события боя."""
    names = sorted(heroes, key=lambda h: -len(h["name"]))
    by_name = {h["name"]: h for h in heroes}
    if party is None:
        party = lambda ses: party_blank()  # noqa: E731
    undone_heads, head = [], None
    for r in rows:
        text, kind = r["text"], r["kind"]
        if r["undo"] is not None:                # первая строка записи: к ней привязана отмена, остальные строки — её последствия
            head = r
        elif not (head and kind == "info" and r["ts"] == head["ts"] and r["user_id"] == head["user_id"]):
            head = None
        if kind == "undo":
            continue
        if (head["undone"] if head else r["undone"]):
            if r["undo"] is not None and kind == "action":
                undone_heads.append((_ts(r["ts"]), text))
            continue
        ses = r["session_number"]
        if text.startswith("🎯 "):                # бросок атаки (строка Мастера): берём только число на кости героя
            for h in names:
                if text.startswith(f"🎯 {h['name']} → "):
                    m = ATTACK_D20.search(text)
                    v = d20_of(m) if m else None
                    if v:
                        bucket(h, ses)["d20"].append(v)
                    m = VERDICT.search(text)
                    if m:                         # «попадание» и «промах» игрок видит и в окне броска
                        b = bucket(h, ses)
                        b["atk"] += 1
                        b["atk_hit"] += m.group(1) != "промах"
                    break
            continue
        if (r["gm_only"] or r["private_to"] is not None) and not text.startswith("Мастер выдаёт "):      # выданное герою — строка личная, а в счёт добычи идёт
            continue
        if text.startswith(("В общую добычу: ", "Деньги в общей добыче: ")):      # нашли: предметы и прибавленные монеты
            p = party(ses)
            p["found"] += len(items_of(text))
            p["found_cp"] += coins_of(text.split(" → ")[0], GAIN)
            continue
        if text.startswith("Мастер выдаёт "):                                         # выдано герою, минуя общий сундук
            rest = text[len("Мастер выдаёт "):]
            h = next((h for h in names if rest.startswith(h["name"] + ": ")), None)
            got, p = items_of(rest), party(ses)
            p["found"] += len(got)
            p["found_cp"] += coins_of(rest[len(h["name"]) + 2:] if h else rest)
            if h:
                bucket(h, ses)["loot"] += len(got)
            continue
        if text.startswith("Добыча распределена"):                                    # совместный раздел по ведомости
            for part in text.split(": ", 1)[-1].split("; "):
                h = next((h for h in names if part.startswith(h["name"] + ": ")), None)
                if h:
                    bucket(h, ses)["loot"] += len(items_of(part))
            continue
        if " из добычи «" in text:                                                    # «Торин забирает из добычи «Лук»»
            h = next((h for h in names if text.startswith((h["name"] + " забирает из добычи «", h["name"] + " получает из добычи «"))), None)
            if h:
                bucket(h, ses)["loot"] += 1
            continue
        m = LEVEL.match(text)
        if m:                                                                         # повышение уровня завершено
            if m.group(1) in by_name:
                bucket(by_name[m.group(1)], ses)["levels"].append(int(m.group(2)))
            continue
        m = XP.match(text)
        if m:
            each = int("".join(m.group(1).split()))
            who_text, _, why = m.group(2).partition(" (")
            who = [by_name[n.strip()] for n in who_text.split(", ") if n.strip() in by_name]
            for h in who:
                bucket(h, ses)["xp"] += each
            party(ses)["xp"].append({"each": each, "n": len(who), "why": why.rstrip(")")})
            continue
        if kind == "rest" and text.startswith("☕ Короткий отдых") and "завершён" not in text:
            party(ses)["short"] += 1
            continue
        if kind == "rest" and text.startswith("🌙 Долгий отдых"):
            party(ses)["long"] += 1
            continue
        if text.startswith("Инициатива: "):
            for h in names:
                m = re.search(r"(?:^Инициатива: |, )" + re.escape(h["name"]) + r" -?\d+ \(к20: (\d+)\)", text)
                if m and 1 <= int(m.group(1)) <= 20:
                    bucket(h, ses)["d20"].append(int(m.group(1)))
            continue
        if text.startswith("🎲 "):                # проверка с листа героя
            for h in names:
                if text.startswith(f"🎲 {h['name']}: "):
                    m = CHECK_D20.search(text)
                    v = d20_of(m) if m else None
                    if v:
                        bucket(h, ses)["d20"].append(v)
                    break
            continue
        h = next((h for h in names if text.startswith(h["name"] + ": ")), None)
        if h is None:
            continue
        b, rest = bucket(h, ses), text[len(h["name"]):]          # «: получает 5 урона → …»
        m = DEATH.match(rest)
        if m:
            v, d = int(m.group(1)), b["death"]
            if 1 <= v <= 20:
                b["d20"].append(v)
                d["n"] += 1
                d["nat20"] += v == 20
                d["nat1"] += v == 1
                d["ok" if (v == 20 or "— успех" in rest or ": успех" in rest) else "fail"] += 1
            continue
        m = TAKEN.match(rest)
        if m:
            b["taken_log"] += int(m.group(1))
            continue
        if rest.startswith(": хиты упали до 0"):
            b["downs"] += 1
            continue
        m = SAVE_D20.search(rest)
        if m and 1 <= int(m.group(1)) <= 20:      # концентрация и повторный спасбросок от состояния
            b["d20"].append(int(m.group(1)))
            continue
        for lvl in SLOT.findall(rest) + PACT.findall(rest):       # ячейки, потраченные в действии, реакции, «Источнике магии»
            b["slots"][int(lvl)] = b["slots"].get(int(lvl), 0) + 1
        if kind == "action":
            sp = spell_of(rest[2:])
            if sp:
                b["spells"][sp["id"]] = b["spells"].get(sp["id"], 0) + 1
    return undone_heads


def read_events(events, heroes, bucket, undone_heads):
    """События боя (combat_events) → счёт героев. e["ses"] — номер сессии боя."""
    by_name = {h["name"]: h for h in heroes}
    by_key = {f"pc:{h['id']}": h for h in heroes}
    for e in events:
        at = _ts(e["created_at"])
        if at and any(t and 0 <= (t - at).total_seconds() <= 2 and text.startswith(e["actor"] + ": ")
                      and e["target"] in text and f" — {e['amount']}" in text for t, text in undone_heads):
            continue                                # действие отменено: событие боя осталось, но в счёт не идёт
        hero = by_name.get(e["actor"]) if e["actor_side"] == "party" else None
        target = by_key.get(e["target_key"])
        if e["effect"] == "damage":
            if hero and e["target_side"] == "enemy":
                b = bucket(hero, e["ses"])
                b["dealt"] += e["amount"]
                b["hits"] += 1
                b["crits"] += e["crit"]
                b["kills"] += e["defeated"]
                if b["best"] is None or e["amount"] > b["best"]["amount"]:
                    b["best"] = {"amount": e["amount"], "label": e["label"], "target": e["target"], "crit": bool(e["crit"]),
                                 "dtype": e["dtype"]}
            elif hero and target is not None and target is not hero:
                bucket(hero, e["ses"])["friendly"] += e["amount"]
            if target is not None:
                bucket(target, e["ses"])["taken_ev"] += e["amount"]
        elif e["effect"] == "heal" and hero:
            bucket(hero, e["ses"])["healed"] += e["amount"]


def total(parts):
    """Счёт героя за несколько сессий. Полученный урон: по каждой сессии — большее из лога и событий боя (лог полнее,
    но его могли очистить)."""
    out = blank()
    out["taken"] = 0
    for b in parts:
        for k in ("dealt", "hits", "friendly", "healed", "crits", "kills", "downs", "atk", "atk_hit", "loot", "xp"):
            out[k] += b[k]
        out["levels"] += b["levels"]
        for k, v in b["slots"].items():
            out["slots"][k] = out["slots"].get(k, 0) + v
        out["taken"] += max(b["taken_log"], b["taken_ev"])
        if b["best"] and (out["best"] is None or b["best"]["amount"] > out["best"]["amount"]):
            out["best"] = b["best"]
        out["d20"] += b["d20"]
        for k, v in b["death"].items():
            out["death"][k] += v
        for k, v in b["spells"].items():
            out["spells"][k] = out["spells"].get(k, 0) + v
    n = len(out["d20"])
    out["rolls"] = n
    out["avg"] = round(sum(out["d20"]) / n, 1) if n else None
    out["avg_text"] = num(out["avg"]) if n else ""
    out["nat20"] = out["d20"].count(20)
    out["nat1"] = out["d20"].count(1)
    out["spell_n"] = sum(out["spells"].values())
    out["slot_n"] = sum(out["slots"].values())
    out["slot_text"] = slots_text(out["slots"])
    out["atk_miss"] = out["atk"] - out["atk_hit"]
    out["atk_pct"] = round(100 * out["atk_hit"] / out["atk"]) if out["atk"] else None
    out["levels"] = sorted(out["levels"])
    out["xp_text"] = spaced(out["xp"])
    out["any"] = bool(out["dealt"] or out["taken"] or out["healed"] or n or out["death"]["n"] or out["spells"] or out["friendly"]
                      or out["atk"] or out["slot_n"] or out["loot"] or out["xp"] or out["levels"])
    return out


def party_total(parts):
    """Счёт отряда за несколько сессий."""
    out = party_blank()
    for p in parts:
        for k in ("found", "found_cp", "short", "long"):
            out[k] += p[k]
        out["xp"] += p["xp"]
    out["any"] = bool(out["found"] or out["found_cp"] or out["short"] or out["long"] or out["xp"])
    return out


def num(v):
    """Дробное число по-русски: 12,5."""
    return str(v).replace(".", ",")


def names_of(hs):
    return " и ".join(h["name"] for h in hs)


def titles(rows, scope_word, show_dealt, admin):
    """Шуточные звания. rows — [(герой, счёт)]; show_dealt — можно ли называть числа урона по врагам."""
    out = []

    def top(key, least=1, lowest=False, among=None):
        pool = [(h, key(s)) for h, s in (among if among is not None else rows)]
        pool = [(h, v) for h, v in pool if v is not None and (lowest or v >= least)]
        if not pool:
            return [], None
        best = (min if lowest else max)(v for _, v in pool)
        return [h for h, v in pool if v == best], best

    def add(icon, name, who, text):
        out.append({"icon": icon, "name": name, "who": names_of(who), "text": text})

    who, v = top(lambda s: s["dealt"])
    if who:
        add("u-combat", "Гроза врагов", who, f"{v} урона врагам" if show_dealt else "больше всех урона врагам")
    who, v = top(lambda s: s["best"]["amount"] if s["best"] else None)
    if who:
        b = next(s for h, s in rows if h is who[0])["best"]
        what = (b["label"] or "удар") + (f" по {b['target']}" if admin and b["target"] else "") + (", крит" if b["crit"] else "")
        add("u-action", f"Удар {scope_word}", who, f"{v} урона одним ударом — {what}" if show_dealt else f"самый сильный удар — {what}")
    who, v = top(lambda s: s["crits"])
    if who:
        add("u-celebrate", "Мастер критов", who, f"критических попаданий: {v}")
    who, v = top(lambda s: s["kills"])
    if who:
        add("u-flag", "Последний удар", who, f"повержено врагов: {v}")
    who, v = top(lambda s: s["taken"])
    if who:
        add("u-shield", "Живой щит", who, f"принял на себя {v} урона")
    who, v = top(lambda s: s["healed"])
    if who:
        add("u-heart", "Добрые руки", who, f"вылечено хитов: {v}")
    aimed = [(h, s) for h, s in rows if s["atk"] >= MIN_ATTACKS]
    if len(aimed) >= 2:                           # меткость сравниваем, только когда есть с кем
        who, v = top(lambda s: s["atk_pct"], among=aimed)
        add("u-ping", "Снайпер", who, aim_text(who, v, rows))
        low, lv = top(lambda s: s["atk_pct"], lowest=True, among=aimed)
        if lv != v:
            add("u-swirl", "Мимо цели", low, aim_text(low, lv, rows))
    else:
        who, v = top(lambda s: s["atk_miss"], least=3)
        if who:
            add("u-swirl", "Мимо цели", who, f"промахов: {v}")
    who, v = top(lambda s: s["slot_n"])
    if who:
        add("u-spell", "Неутомимый чародей", who, f"потрачено ячеек заклинаний: {v}")
    who, v = top(lambda s: s["loot"])
    if who:
        add("u-chest", "Хомяк отряда", who, f"вещей из общей добычи: {v}")
    ranked = [(h, s) for h, s in rows if s["rolls"] >= MIN_ROLLS]
    if len(ranked) >= 2:                          # среднее сравниваем, только когда есть с кем
        who, v = top(lambda s: s["avg"], among=ranked)
        add("u-dice", "Любимец костей", who, f"в среднем {num(v)} на к20 ({names_rolls(who, rows)})")
        low, lv = top(lambda s: s["avg"], lowest=True, among=ranked)
        if lv != v:
            add("u-dice", f"Самый невезучий кубик {scope_word}", low, f"в среднем {num(lv)} на к20 ({names_rolls(low, rows)})")
    else:
        who, v = top(lambda s: s["nat1"])
        if who:
            add("u-dice", f"Самый невезучий кубик {scope_word}", who, f"единиц на к20: {v}")
    who, v = top(lambda s: s["nat20"])
    if who:
        add("u-celebrate", "Двадцатка!", who, f"натуральных 20: {v}")
    who, v = top(lambda s: s["death"]["n"])
    if who:
        d = next(s for h, s in rows if h is who[0])["death"]
        add("u-hourglass", "На волосок от смерти", who, f"спасбросков от смерти: {v} (успехов {d['ok']}, провалов {d['fail']})")
    who, v = top(lambda s: s["friendly"])
    if who:
        add("u-eye", "Огонь по своим", who, f"{v} урона союзникам")
    return out


def aim_text(who, pct, rows):
    s = next(s for h, s in rows if h is who[0])
    return f"{pct}% атак в цель" + (f" ({s['atk_hit']} из {s['atk']})" if len(who) == 1 else "")


def names_rolls(who, rows):
    n = next(s for h, s in rows if h is who[0])["rolls"]
    return f"бросков: {n}"


def top_spells(rows, limit=10):
    """Самые частые заклинания отряда: [{id, name, n, by: «Элара × 3, Торин»}]."""
    allsp = {}
    for h, s in rows:
        for sid, n in s["spells"].items():
            allsp.setdefault(sid, []).append((n, h["name"]))
    out = []
    for sid, by in allsp.items():
        by.sort(key=lambda x: (-x[0], x[1]))
        out.append({"id": sid, "name": D.SPELLS_BY_ID[sid]["name"], "n": sum(n for n, _ in by),
                    "by": ", ".join(name + (f" × {n}" if n > 1 else "") for n, name in by)})
    out.sort(key=lambda x: (-x["n"], x["name"]))
    return out[:limit]


def best_of(items, key, lowest=False):
    """Сессии с наибольшим (наименьшим) значением: ([номера], значение) или ([], None)."""
    pool = [(it["n"], key(it)) for it in items if key(it) is not None]
    if not pool:
        return [], None
    v = (min if lowest else max)(x for _, x in pool)
    return [n for n, x in pool if x == v], v


def sessions_word(ns):
    return ("сессия " if len(ns) == 1 else "сессии ") + " и ".join(str(n) for n in ns)


def compare(items, show_dealt):
    """«Сессии рядом»: самые-самые по сессиям. items — строки таблицы сравнения."""
    out = []
    ns, v = best_of(items, lambda it: it["taken"] or None)
    if ns:
        out.append({"name": "Самая кровавая", "who": sessions_word(ns), "text": f"получено {v} урона"})
    if show_dealt:
        ns, v = best_of(items, lambda it: it["dealt"] or None)
        if ns:
            out.append({"name": "Самая разгромная", "who": sessions_word(ns), "text": f"{v} урона врагам"})
    lucky = [it for it in items if it["rolls"] >= MIN_ROLLS]
    if len(lucky) >= 2:
        ns, v = best_of(lucky, lambda it: it["avg"])
        out.append({"name": "Самая удачливая", "who": sessions_word(ns), "text": f"в среднем {num(v)} на к20"})
        low, lv = best_of(lucky, lambda it: it["avg"], lowest=True)
        if lv != v:
            out.append({"name": "Самая невезучая", "who": sessions_word(low), "text": f"в среднем {num(lv)} на к20"})
    ns, v = best_of(items, lambda it: it["fights"] or None)
    if ns:
        out.append({"name": "Больше всего боёв", "who": sessions_word(ns), "text": f"{v} {plural(v, 'бой', 'боя', 'боёв')}"})
    timed = [it for it in items if it["minutes"]]
    if len(timed) >= 2:
        ns, v = best_of(timed, lambda it: it["minutes"])
        out.append({"name": "Самая долгая", "who": sessions_word(ns), "text": f"за столом {hours_text(v)}"})
    return out


def install(a):
    app, get_db = a.app, a.get_db

    def gather(cid):
        """Счёт героев по сессиям: ({(id героя, номер сессии): счёт}, герои, бои). Номер None — вне сессий."""
        db = get_db()
        heroes = [{"id": ch["id"], "name": ch["name"], "portrait": ch.get("portrait") or "", "status": ch["status"],
                   "cls": multiclass.names(ch["calc"]), "level": ch["calc"].get("level")}
                  for ch in a.load_characters("c.campaign_id = ?", (cid,))]
        buckets, parties = {}, {}

        def bucket(h, ses):
            return buckets.setdefault((h["id"], ses), blank())

        def party(ses):
            return parties.setdefault(ses, party_blank())
        log = db.execute("SELECT kind, text, ts, user_id, session_number, gm_only, private_to, undo IS NOT NULL AS has_undo, undone"
                         " FROM log_entries WHERE campaign_id = ? ORDER BY sort", (cid,)).fetchall()
        log = [dict(r, undo=True if r["has_undo"] else None) for r in log]
        undone_heads = read_log(log, heroes, bucket, party)
        ses = a.running_session(cid)
        fights = [dict(r) for r in db.execute("SELECT combat_id, session_number, rounds FROM combat_reports WHERE campaign_id = ?"
                                              " AND combat_id NOT IN (SELECT id FROM combats)", (cid,))]
        ses_of = {f["combat_id"]: f["session_number"] for f in fights}
        now_ses = ses["number"] if ses else None
        events = [dict(e, ses=ses_of.get(e["combat_id"], now_ses)) for e in      # отменённые действия (log_id) — не в счёт
                  db.execute("SELECT e.* FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id"
                             " WHERE e.campaign_id = ? AND COALESCE(l.undone, 0) = 0 ORDER BY e.id", (cid,))]
        read_events(events, heroes, bucket, undone_heads)
        return buckets, heroes, fights, parties

    def minutes_of(s, now):
        """Сколько минут сессия шла за столом (с перерывами) или None: время начала не записано или сессию забыли
        закончить (дольше суток)."""
        start = _ts(s["started_at"])
        end = _ts(s["finished_at"]) or (now if s["status"] == "running" else None)
        mins = int((end - start).total_seconds() // 60) if start and end and end >= start else None
        return mins if mins is not None and mins <= MAX_TABLE_MIN else None

    def chronicle(sessions, numbers_all, buckets, heroes, fights, parties, sel, now, cid=None):
        """Летопись отряда: что было в каждой сессии — время за столом и в мире, бои, отдых, новые уровни, опыт,
        найденная добыча. sessions — {номер: строка sessions}; sel — одна сессия или None (вся кампания)."""
        cfg = a.cal_cfg(cid)
        keys = [n for n in sorted(sessions) if sel is None or n == sel] + ([None] if sel is None else [])
        items = []
        for n in keys:
            s = sessions.get(n)
            facts = []
            if s is not None:
                mins = minutes_of(s, now)
                if mins is not None:
                    facts.append(("За столом", ("идёт уже " if s["status"] == "running" else "") + hours_text(mins)))
                if s["world_start"] is not None:
                    w = wcal.date_text(s["world_start"], cfg, year=False)
                    if s["world_end"] is not None:
                        w += f" → {wcal.date_text(s['world_end'], cfg, year=False)}, {wcal.passed(wcal.span_text(s['world_end'] - s['world_start'], cfg))}"
                    facts.append(("В мире", w))
            fs = [f for f in fights if f["session_number"] == n]
            if fs:
                longest = max(f["rounds"] for f in fs)
                rounds = sum(f["rounds"] for f in fs)
                facts.append(("Бои", f"{len(fs)} {plural(len(fs), 'бой', 'боя', 'боёв')}, {rounds} {plural(rounds, 'раунд', 'раунда', 'раундов')}"
                              + (f"; самый долгий — {longest} {plural(longest, 'раунд', 'раунда', 'раундов')}" if len(fs) > 1 else "")))
            pt = party_total([parties[n]] if n in parties else [])
            if pt["short"] or pt["long"]:
                facts.append(("Отдых", ", ".join(x for x in (
                    (f"короткий × {pt['short']}" if pt["short"] > 1 else "короткий") if pt["short"] else "",
                    (f"долгий × {pt['long']}" if pt["long"] > 1 else "долгий") if pt["long"] else "") if x)))
            ups = [(h["name"], lv) for h in heroes for lv in sorted(buckets.get((h["id"], n), {}).get("levels", []))]
            if ups:
                facts.append(("Новый уровень", ", ".join(f"{name} — {lv}" for name, lv in ups)))
            if pt["xp"]:
                facts.append(("Опыт", ", ".join(f"+{spaced(x['each'])} каждому" + (f" ({x['why']})" if x["why"] else "") for x in pt["xp"])))
            if pt["found"] or pt["found_cp"]:
                facts.append(("Нашли", ", ".join(x for x in (
                    f"{pt['found']} {plural(pt['found'], 'вещь', 'вещи', 'вещей')}" if pt["found"] else "",
                    f"монет на {money(pt['found_cp'])}" if pt["found_cp"] else "") if x)))
            if facts:
                items.append({"n": n, "title": s["title"] if s is not None else "", "date": s["date"] if s is not None else "",
                              "running": s is not None and s["status"] == "running", "facts": facts, "link": n in numbers_all})
        return items

    def session_numbers(cid):
        """Номера сессий, по которым есть что считать (для ссылок «Статистика сессии»)."""
        db = get_db()
        return {r[0] for r in db.execute("SELECT DISTINCT session_number FROM log_entries WHERE campaign_id = ? AND session_number IS NOT NULL"
                                         " AND gm_only = 0 AND kind IN ('action', 'track', 'check', 'combat')", (cid,))} | \
               {r[0] for r in db.execute("SELECT DISTINCT session_number FROM combat_reports WHERE campaign_id = ?"
                                         " AND session_number IS NOT NULL", (cid,))}

    app.jinja_env.globals["stats_sessions"] = session_numbers

    def session_brief(cid, number):
        """Итоги одной сессии для титров на телевизоре (turntables/stage.py): звания, названия находок, строки летописи.
        Глазами игроков: урон врагам числом — только если их хиты открыты."""
        buckets, heroes, fights, parties = gather(cid)
        rows = [(h, total([b for (hid, ses), b in buckets.items() if hid == h["id"] and ses == number])) for h in heroes]
        rows = [(h, s) for h, s in rows if s["any"]]
        known = {s["number"]: s for s in get_db().execute("SELECT number, title, date, status, started_at, finished_at, world_start, world_end"
                                                           " FROM sessions WHERE campaign_id = ? AND status != 'planned' AND number = ?", (cid, number))}
        found = []
        for r in get_db().execute("SELECT text FROM log_entries WHERE campaign_id = ? AND session_number = ? AND gm_only = 0 AND private_to IS NULL"
                                  " AND COALESCE(undone, 0) = 0 AND text LIKE 'В общую добычу: %' ORDER BY sort", (cid, number)):
            found += [name + (f" × {n}" if n > 1 else "") for name, n in items_of(r["text"])]
        story = chronicle(known, set(), buckets, heroes, fights, parties, number, _ts(a.now()), cid)
        return {"titles": titles(rows, "сессии", a.campaign_rules(cid)["enemy_hp"] == "numbers", False),
                "found": list(dict.fromkeys(found)), "facts": story[0]["facts"] if story else []}

    a.stats_session = session_brief

    @app.route("/campaign/<int:cid>/stats")
    @a.login_required
    def campaign_stats(cid):
        c = a.get_campaign(cid)
        if not a.can_see_campaign(cid):
            abort(403)
        admin = a.is_admin()
        buckets, heroes, fights, parties = gather(cid)
        known = {s["number"]: s for s in get_db().execute("SELECT number, title, date, status, started_at, finished_at, world_start, world_end"
                                                           " FROM sessions WHERE campaign_id = ? AND status != 'planned' ORDER BY id", (cid,))}
        now = _ts(a.now())
        with_data = {ses for (_, ses), b in buckets.items() if ses is not None and total([b])["any"]} | \
                    {f["session_number"] for f in fights if f["session_number"] is not None} | \
                    {ses for ses, p in parties.items() if ses is not None and party_total([p])["any"]}
        numbers = sorted(n for n in with_data if n in known)
        sel = request.args.get("session", type=int)
        if sel is not None and sel not in known:
            abort(404)
        scope = (lambda ses: ses == sel) if sel is not None else (lambda ses: True)
        rows = [(h, total([b for (hid, ses), b in buckets.items() if hid == h["id"] and scope(ses)])) for h in heroes]
        pt = party_total([p for ses, p in parties.items() if scope(ses)])
        idle = [h["name"] for h, s in rows if not s["any"] and h["status"] == "alive"]
        rows = [(h, s) for h, s in rows if s["any"]]
        show_dealt = admin or a.campaign_rules(cid)["enemy_hp"] == "numbers"
        mine = [f for f in fights if scope(f["session_number"])]
        peak = {k: max([s[k] for _, s in rows] or [0]) or 1 for k in ("dealt", "taken", "healed")}
        party = {"fights": len(mine), "rounds": sum(f["rounds"] for f in mine),
                 "dealt": sum(s["dealt"] for _, s in rows), "taken": sum(s["taken"] for _, s in rows),
                 "healed": sum(s["healed"] for _, s in rows), "crits": sum(s["crits"] for _, s in rows),
                 "kills": sum(s["kills"] for _, s in rows), "rolls": sum(s["rolls"] for _, s in rows),
                 "nat20": sum(s["nat20"] for _, s in rows), "nat1": sum(s["nat1"] for _, s in rows),
                 "death": sum(s["death"]["n"] for _, s in rows), "spells": sum(s["spell_n"] for _, s in rows),
                 "atk": sum(s["atk"] for _, s in rows), "atk_hit": sum(s["atk_hit"] for _, s in rows),
                 "slots": sum(s["slot_n"] for _, s in rows), "found": pt["found"], "found_cp": money(pt["found_cp"]) if pt["found_cp"] else ""}
        party["atk_pct"] = round(100 * party["atk_hit"] / party["atk"]) if party["atk"] else None
        cards = []
        for h, s in sorted(rows, key=lambda x: (-x[1]["dealt"], -x[1]["taken"], x[0]["name"])):
            best = s["best"] and dict(s["best"], target=s["best"]["target"] if admin else "",
                                      amount=s["best"]["amount"] if show_dealt else None)
            cards.append({"hero": dict(h, portrait=url_for("portrait_file", name=h["portrait"]) if h["portrait"] else "",
                                       url=url_for("character_view", cid=h["id"])),
                          "s": dict(s, best=best, dealt=s["dealt"] if show_dealt else None,
                                    spells=[{"id": sid, "name": D.SPELLS_BY_ID[sid]["name"], "n": n} for sid, n in
                                            sorted(s["spells"].items(), key=lambda x: (-x[1], D.SPELLS_BY_ID[x[0]]["name"]))[:3]]),
                          "share": {"dealt": round(100 * s["dealt"] / peak["dealt"]), "taken": round(100 * s["taken"] / peak["taken"]),
                                    "healed": round(100 * s["healed"] / peak["healed"])},
                          "pct": round(100 * s["dealt"] / party["dealt"]) if party["dealt"] else 0})
        if not show_dealt:
            party["dealt"] = None
        word = "сессии" if sel is not None else "кампании"
        table = []                                # «Сессии рядом» — только по всей кампании и когда есть хотя бы две
        if sel is None and len(numbers) >= 2:
            for n in numbers:
                t = total([b for (hid, ses), b in buckets.items() if ses == n])
                fs = [f for f in fights if f["session_number"] == n]
                mins = minutes_of(known[n], now)
                table.append({"n": n, "title": known[n]["title"], "fights": len(fs), "rounds": sum(f["rounds"] for f in fs),
                              "dealt": t["dealt"], "taken": t["taken"], "crits": t["crits"], "downs": t["downs"], "rolls": t["rolls"],
                              "avg": t["avg"], "avg_text": t["avg_text"] if t["rolls"] >= MIN_ROLLS else "", "slots": t["slot_n"],
                              "atk_pct": t["atk_pct"], "minutes": mins if known[n]["status"] != "running" else None,
                              "time": hours_text(mins) if mins is not None else ""})
            peak = max([it["taken"] for it in table] + [1])
            for it in table:
                it["share"] = round(100 * it["taken"] / peak)
                if not show_dealt:
                    it["dealt"] = None
        story = chronicle(known, set(numbers), buckets, heroes, fights, parties, sel, now, cid)
        played = [s for s in known.values() if s["status"] in ("finished", "running")]
        total_min = sum(m for m in (minutes_of(s, now) for s in played) if m)
        starts = [s["world_start"] for s in known.values() if s["world_start"] is not None]
        ends = [s["world_end"] for s in known.values() if s["world_end"] is not None]
        wt = c["world_time"] if "world_time" in c.keys() else None
        world_end = max(ends + ([wt] if wt is not None and starts else []) or [None]) if starts else None
        summary = {"sessions": len(played), "time": hours_text(total_min) if total_min else "",
                   "world": wcal.span_text(world_end - min(starts), a.cal_cfg(cid)) if starts and world_end is not None and world_end > min(starts) else "",
                   "levels": sum(len(s["levels"]) for _, s in rows), "short": pt["short"], "long": pt["long"]}
        return render_template("campaign_stats.html", c=c, sel=sel, numbers=[(n, known[n]) for n in numbers], cards=cards, idle=idle,
                               party=party, titles=titles(rows, word, show_dealt, admin), spells=top_spells(rows),
                               show_dealt=show_dealt, word=word, min_rolls=MIN_ROLLS, min_attacks=MIN_ATTACKS, ses=known.get(sel),
                               table=table, bests=compare(table, show_dealt), story=story, summary=summary)
