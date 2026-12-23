"""Таблицы осложнений погони: город, дикая местность и свои таблицы Мастера с пометкой «Для погони».

Свою таблицу случайностей (turntables/random_tables.py) Мастер отмечает «Для погони» — и она встаёт в выбор местности
при старте: порт, крыши, подземелье. Работает в обеих погонях: без поля (turntables/party_chase.py) и на поле
(turntables/vtt_chase.py). Погоня берёт копию таблицы в начале и при смене местности: правка или удаление таблицы
идущую погоню не меняет.

Бросок строки хранится отдельно от текста — действием строки: спасбросок (характеристика, Сл, урон, состояние) и проверка
открываются окном у игрока, как бы ни был написан текст. Нет действия — бросок ищется в тексте («спасбросок Ловкости Сл 10»).
Остальные действия (атака, состояние, вещь, бой) Мастер делает кнопкой: окно «Бросок по таблице» сразу на нужной строке.

Кость у своей таблицы своя. Число, которого нет ни в одной строке, и строка «Без осложнений» — осложнения нет.
"""
import json
import re

from turntables import chase_rules as CR
from turntables import random_tables as RT
from turntables import random_tables_data as RD
from turntables import vtt_chase as VC

NONE_RX = re.compile(r"^\W*(без осложнени|осложнени\w* нет|ничего\W*$)", re.I)
PREFIX_RX = re.compile(r"^\s*(осложнения\s+)?погон[яи]\s*[:.—–-]\s*", re.I)
ALONE = ("loot", "combat", "action", "item", "passive")      # действия строки, которым не нужна сама цель осложнения


def title(name):
    """Название местности из названия таблицы: «Осложнения погони: порт» → «Порт»."""
    s = PREFIX_RX.sub("", name or "").strip() or (name or "").strip()
    return s[:1].upper() + s[1:]


def own(db):
    """Свои таблицы «Для погони»: [{k, name, die, id}] по названию."""
    rows = [{"k": f"t:{r['id']}", "name": title(r["name"]), "die": r["die"] if r["die"] in RT.DICE else 20, "id": r["id"]}
            for r in db.execute("SELECT id, name, die FROM random_tables WHERE chase = 1")]
    return sorted(rows, key=lambda t: t["name"].lower())


def options(db, ch=None):
    """Свои таблицы для списка «Местность»; у идущей погони в нём есть и её таблица, даже если ту уже удалили."""
    out = own(db)
    t = (ch or {}).get("table")
    if t and not any(o["k"] == ch["terrain"] for o in out):
        out.append({"k": ch["terrain"], "name": t["name"], "die": t["die"], "id": t["id"]})
    return out


def take(db, k):
    """Выбор местности → {terrain, table} для данных погони; пусто — город. Такой таблицы нет (удалили, сняли пометку) — None."""
    k = k or "city"
    if k in VC.TERRAINS:
        return {"terrain": k, "table": None}
    r = db.execute("SELECT * FROM random_tables WHERE id = ? AND chase = 1", (k[2:],)).fetchone() if k.startswith("t:") and k[2:].isdigit() else None
    if r is None:
        return None
    die = r["die"] if r["die"] in RT.DICE else 20
    return {"terrain": k, "table": {"id": r["id"], "name": title(r["name"]), "die": die, "rows": RT.clean_rows(json.loads(r["rows"] or "[]"), die)}}


def name(ch):
    return ch["table"]["name"] if ch.get("table") else VC.TERRAINS.get(ch.get("terrain"), VC.TERRAINS["city"])


def die(ch):
    return ch["table"]["die"] if ch.get("table") else 20


def row(ch, roll):
    """Строка осложнения по выпавшему: {text, act, key, at} или None — без осложнений.
    key и at — таблица и число для окна «Бросок по таблице»."""
    t = ch.get("table")
    if t:
        r = RT.row_for(t["rows"], roll)
        if r is None or (not r["act"] and NONE_RX.match(r["text"])):
            return None
        return {"text": r["text"], "act": r["act"], "key": str(t["id"]), "at": r["lo"]}
    k = ch.get("terrain") if ch.get("terrain") in VC.TERRAINS else "city"
    text = VC.complication(k, roll, CR.nums(ch)["chase_comp"])
    if text is None:
        return None
    i = VC.COMPLICATIONS[k].index(text)
    return {"text": text, "act": RD.CHASE_ACTS[k][i], "key": f"chase-{k}", "at": i + 1}


def same_now(db, got):
    """Строка в самой таблице та же, что в погоне: иначе кнопка открыла бы другое действие."""
    if not got["key"].isdigit():
        return True
    r = db.execute("SELECT die, rows FROM random_tables WHERE id = ?", (got["key"],)).fetchone()
    now = r and RT.row_for(RT.clean_rows(json.loads(r["rows"] or "[]"), r["die"]), got["at"])
    return bool(now) and (now["text"], now["act"]) == (got["text"], got["act"])


def strike(a, cid, ch, r, roll, to=None, ask=True, meta=None, key_of=None):
    """Осложнение по броску участника r: кому досталось, окно у игрока, кнопка Мастеру. Возвращает участника; остальное —
    в ch["last"]: asked — что открылось у игрока, gs — номер спасброска, do — действие строки кнопкой."""
    got = row(ch, roll)
    hit = CR.trouble(ch, r, roll, got and got["text"], to)
    last = ch["last"]
    last["die"] = die(ch)
    if not got:
        return hit
    key, act = (key_of(hit) if key_of else hit.get("key")) or "", got["act"]
    if ask:
        asked, gid = CR.open_for_player(a, cid, key, hit["name"], got["text"], dict(meta or {}, chase=hit["id"]), act=act)
        if asked:
            last["asked"] = asked
        if gid:
            last["gs"] = gid
    done = last.get("asked") and act and act["t"] in ("save", "check")
    if act and not done and (act["t"] in ALONE or key and a.combat_creature(key, cid)) and same_now(a.get_db(), got):
        last["do"] = {"key": got["key"], "at": got["at"], "who": key, "text": RT.act_text(act)}
    return hit
