"""Нулевая сессия: ход от записок до создания героев. Настройки — в session_zero.py.

Ход кампании (zero_run.phase):
  class      — игроки бросают в чашу записки с классами;
  class_open — Мастер перемешал: записки раскрыты, он их принимает, возвращает или решает совпадения;
  race, race_open — то же с расами;
  room       — игроки создают героев: класс и раса вписаны из записок, менять их может только Мастер. На телевизоре —
               комната ожидания: у каждого своё место, деления — этапы пути героя (zero_stage), «готов» — согласован;
  cards      — согласованы все: финал комнаты и представление отряда; само кончается, когда экран доиграл;
  done       — нулевая сессия кончилась, обычный сайт.

Записка (zero_slip.state): draft — ещё не в чаше (достал назад или объявлен новый круг), thrown — в чаше или на столе,
accepted — принята (печать), burnt — проиграла жребий, returned — вернул Мастер, folded — новая записка сложена и ждёт
остальных. У сгоревшей и возвращённой место на столе пустует, пока автор не напишет новую.

Складывание. Когда на раскрытом столе пустует место (жребий, возврат), все за столом складывают записку заново: у кого
выбор остался — свою же, одним нажатием; кто проиграл — новую. Новые записки ложатся на стол, только когда сложили все:
иначе по одному выбирающему за столом было бы видно, чья записка сейчас упадёт. Кто уже сложил, знает только сервер
(zero_run.data → folds); наружу — лишь счёт.

Записки анонимны. Автор хранится только в zero_slip.uid; ни одна страница и ни один ответ сайта его не называет:
Мастеру и телевизору записка известна по месту на столе (pos), а место выдаёт случай. Игрок видит только свою записку.

Подключение: install(app_module) в конце app.py после session_zero; upgrade(db) вызывает init_db.
"""
import json
import math
import re
import secrets
import time

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from turntables import book_rules, dnd_data, people_names, race_copy, ritual_live, session_zero

KINDS = ("class", "race")
SLIP_PHASES = {"class": "class", "class_open": "class", "race": "race", "race_open": "race"}
OPEN = ("class_open", "race_open")
NEED = ("draft", "burnt", "returned")          # автору надо написать записку (заново)
WAIT = NEED + ("folded",)                      # место на столе ждёт записку: её ещё пишут или она сложена и ждёт остальных
ON_TABLE = ("thrown", "accepted")
SHUFFLE_MS, REVEAL_STEP_MS = 5200, 1700        # сколько телевизор перемешивает и сколько раскрывает одну записку
LOT_MS = 4200                                  # сколько телевизор тянет жребий: до конца планшеты исхода не показывают
ROOM_OUT_MS = 6400                             # финал комнаты на экране: отряд уходит (TIMING.departing в static/ritual.js) и гаснет
# Путь героя в комнате создания: пять этапов конструктора (templates/character_edit.html, .cw-stage) и «отправлен Мастеру».
STAGES = ("Происхождение", "Призвание", "Способности", "Магия и снаряжение", "Личность")
STAGE_ICONS = ("world", "fight", "dice", "loot", "heart")
DIVISIONS = len(STAGES) + 1
# Раздел конструктора → (этап, чем занят игрок). Подпись с делом — только при открытых героях: «выбирает заклинания»
# выдало бы заклинателя; при загадке экран называет один этап.
SECTIONS = {
    "race": (0, "Изучает расу"), "background": (0, "Выбирает предысторию"),
    "class": (1, "Изучает класс"), "choices": (1, "Выбирает умения класса"), "feats": (1, "Выбирает черты"),
    "abilities": (2, "Распределяет характеристики"), "past": (2, "Вспоминает пройденные уровни"), "skills": (2, "Выбирает навыки"), "prof": (2, "Выбирает владения и языки"),
    "gifts": (2, "Решает, что убрать у героя"),
    "spells": (3, "Выбирает заклинания"), "infusions": (3, "Выбирает инфузии"), "equipment": (3, "Собирает снаряжение"),
    "combat": (3, "Считает хиты и защиту"), "own": (3, "Вписывает свои числа"),
    "alignment": (4, "Выбирает мировоззрение"), "personality": (4, "Придумывает характер"), "appearance": (4, "Описывает внешность"),
    "backstory": (4, "Пишет историю героя"), "features": (4, "Записывает умения"),
}
LAYOUT = {1: (1,), 2: (2,), 3: (2, 1), 4: (2, 2), 5: (3, 2), 6: (3, 3), 7: (2, 3, 2), 8: (3, 3, 2)}
SUB_SHORT = {("human", "standard"): "обычный", ("human", "variant"): "вариант"}
KIND_WORD = {"class": "класс", "race": "раса"}


def upgrade(db):
    db.execute("""CREATE TABLE IF NOT EXISTS zero_run (
        cid     INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
        phase   TEXT NOT NULL DEFAULT 'class',
        rev     INTEGER NOT NULL DEFAULT 1,     -- растёт с каждым изменением: страницы сверяют и перечитывают
        started REAL NOT NULL,
        data    TEXT NOT NULL DEFAULT '{}'      -- правила круга, время раскрытия, номер круга, последнее событие
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS zero_slip (
        id    INTEGER PRIMARY KEY AUTOINCREMENT,
        cid   INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
        kind  TEXT NOT NULL,                    -- class | race
        uid   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,   -- автор: наружу не выдаётся
        value TEXT NOT NULL,
        sub   TEXT NOT NULL DEFAULT '',         -- подраса
        state TEXT NOT NULL DEFAULT 'thrown',
        pos   INTEGER,                          -- место на столе после перемешивания
        back  TEXT NOT NULL DEFAULT '[]',       -- что Мастер этому автору уже вернул в этом круге
        UNIQUE (cid, kind, uid)
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS zero_stage (
        cid   INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
        uid   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        sec   TEXT NOT NULL DEFAULT '',         -- раздел конструктора, который игрок читает сейчас
        top   INTEGER NOT NULL DEFAULT 0,       -- самый дальний этап, до которого он дошёл: деления назад не гаснут
        at    REAL NOT NULL DEFAULT 0,
        PRIMARY KEY (cid, uid)
    )""")


def rows_for(n):
    """Раскладка записок плитками: сколько в каждом ряду (2 → 2; 3 → 2+1; 5 → 3+2; 7 → 2+3+2; 8 → 3+3+2)."""
    if n in LAYOUT:
        return list(LAYOUT[n])
    if n <= 0:
        return []
    k = math.ceil(n / 4)
    base, extra = divmod(n, k)
    return [base + (1 if i < extra else 0) for i in range(k)]


def sub_short(race, sub):
    """Подраса для скобок: «Лесной эльф» → «лесной», «Тёмный эльф (дроу)» → «тёмный, дроу», «Дженази огня» → «огня»."""
    if (race_copy.kind_of(race), sub["id"]) in SUB_SHORT:
        return SUB_SHORT[race_copy.kind_of(race), sub["id"]]
    text = re.sub(r"(?i)(?<![\w-])" + re.escape(race["name"]) + r"(?![\w])-?", " ", sub["name"])
    text = re.sub(r"\s*\(([^)]*)\)", r", \1", text)
    text = " ".join(text.split()).strip(" ,-")
    return (text or sub["name"]).lower()


def label(kind, value, sub=""):
    """Слово на записке: «Воин», «Эльф (лесной)»."""
    if kind == "class":
        return (dnd_data.CLASSES_BY_ID.get(value) or {}).get("name", value)
    race = dnd_data.RACES_BY_ID.get(value)
    if not race:
        return value
    found = next((s for s in race["subraces"] if s["id"] == sub), None)
    return f"{race['name']} ({sub_short(race, found)})" if found else race["name"]


def top(kind, value):
    """По чему сверять повторы: у варианта расы («Тифлинг (кровь архидьявола)») — основная раса, у класса — он сам."""
    return kind == "race" and (dnd_data.RACES_BY_ID.get(value) or {}).get("of") or value


def valid(kind, value, sub):
    if kind == "class":
        return value in dnd_data.CLASSES_BY_ID and not sub
    race = dnd_data.RACES_BY_ID.get(value)
    if not race:
        return False
    subs = [s["id"] for s in race["subraces"]]
    return sub in subs if subs else not sub


def options(rules=None):
    """Из чего игрок выбирает записку: классы и расы с подрасами (для страницы игрока). Выключенных в кампании рас нет."""
    return {
        "class": [{"id": c["id"], "name": c["name"], "desc": c["desc"], "meta": f"к{c['hit_die']} · {c['primary']}"}
                  for c in dnd_data.CLASSES if not c.get("off") and not (rules and book_rules.class_off(rules, c["id"]))],
        "race": [{"id": r["id"], "name": r["name"], "desc": r["desc"], "group": dnd_data.RARITY[r["rarity"]],
                  "sub_title": r.get("subraces_label") or "Подраса",
                  "subs": [{"id": s["id"], "name": s["name"], "short": sub_short(r, s), "desc": s.get("desc", "")}
                           for s in r["subraces"] if not (rules and book_rules.race_off(rules, r["id"], s["id"]))]} for r in dnd_data.RACES if not (rules and book_rules.race_off(rules, r["id"]))],
    }


def install(a):
    app, db = a.app, a.get_db

    # ---------- ход ----------
    def run(cid):
        return db().execute("SELECT * FROM zero_run WHERE cid = ?", (cid,)).fetchone()

    def active(cid):
        r = run(cid)
        return r if r is not None and r["phase"] != "done" else None

    def info(r):
        try:
            d = json.loads(r["data"] or "{}")
        except ValueError:
            d = {}
        return d if isinstance(d, dict) else {}

    def write(r, phase=None, event=None, **changes):
        d = info(r)
        d.update(changes)
        if event:       # последнее событие — телевизору: что именно сейчас произошло на столе
            d["event"] = dict(event, n=(d.get("event") or {}).get("n", 0) + 1, at=time.time())
        db().execute("UPDATE zero_run SET phase = ?, rev = rev + 1, data = ? WHERE cid = ?",
                     (phase or r["phase"], json.dumps(d, ensure_ascii=False), r["cid"]))

    def wipe(cid):
        for table in ("zero_slip", "zero_stage", "zero_run"):
            db().execute(f"DELETE FROM {table} WHERE cid = ?", (cid,))

    def start(cid):
        """Открыть записки кампании. Уже шедшую (и оконченную) нулевую сессию не трогает."""
        if run(cid) is not None:
            return False
        db().execute("INSERT INTO zero_run (cid, phase, rev, started, data) VALUES (?, 'class', 1, ?, '{}')", (cid, time.time()))
        return True

    def after_ritual(cid):
        """Ритуал сбора окончен: у кампании с прологом игроков сразу ждут записки."""
        c = db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
        if c is not None and session_zero.settings(c)["prologue"]:
            start(cid)

    def finish(cid):
        r = active(cid)
        if r is not None:
            write(r, "done", event={"type": "done"})

    def party(cid):
        """Кто создаёт героя в комнате: участники с принятой запиской класса, по алфавиту — место не выдаёт записку."""
        return db().execute(
            "SELECT u.id, u.username FROM zero_slip s JOIN users u ON u.id = s.uid JOIN campaign_members m"
            " ON m.user_id = u.id AND m.campaign_id = s.cid WHERE s.cid = ? AND s.kind = 'class' AND s.state = 'accepted'"
            " AND u.is_admin = 0 ORDER BY u.username COLLATE NOCASE, u.id", (cid,)).fetchall()

    def cards_ms(r):
        """Сколько экран доигрывает после того, как согласован последний герой: финал комнаты и карточки отряда —
        они вылетают по одной (turntables/hero_cards.py, static/hero-cards.js)."""
        return ROOM_OUT_MS + a.hero_cards_deck_ms(r["cid"], r)

    def advance(cid):
        """Что наступает само: согласованы все — финал комнаты; экран доиграл — нулевая сессия окончена.
        Зовётся из опросов страниц и телевизора; запись — только когда пора."""
        r = active(cid)
        if r is None or r["phase"] not in ("room", "cards"):
            return
        if r["phase"] == "room":
            people = party(cid)
            if not people or any(hero_state(cid, p["id"])["state"] != "approved" for p in people):
                return
        elif (time.time() - (info(r).get("cards_at") or 0)) * 1000 < cards_ms(r):
            return
        locked()
        r = active(cid)
        if r is not None and r["phase"] == "room":
            write(r, "cards", event={"type": "cards"}, cards_at=time.time())
            if a.tv_screen()["campaign_id"] == cid:       # карточкам нужен отряд: экран возвращается к нему
                a.tv_screen_set(page="party", arg="", scroll=0)
        elif r is not None and r["phase"] == "cards":
            write(r, "done", event={"type": "done"})
        db().commit()

    def members(cid):
        return [row[0] for row in db().execute(
            "SELECT m.user_id FROM campaign_members m JOIN users u ON u.id = m.user_id"
            " WHERE m.campaign_id = ? AND u.is_admin = 0", (cid,))]

    def slips(cid, kind):
        return db().execute("SELECT * FROM zero_slip WHERE cid = ? AND kind = ? ORDER BY pos IS NULL, pos, id", (cid, kind)).fetchall()

    def slip_of(cid, kind, uid):
        return db().execute("SELECT * FROM zero_slip WHERE cid = ? AND kind = ? AND uid = ?", (cid, kind, uid)).fetchone()

    def plays(r, uid):
        """Участник жеребьёвки: пока собирают классы — любой игрок кампании, потом — только бросившие записку."""
        if r["phase"] == "class":
            return uid in members(r["cid"])
        return slip_of(r["cid"], "class", uid) is not None

    def expected(r):
        """Кто пишет записку этого круга."""
        cid, phase = r["cid"], r["phase"]
        if phase == "class":
            return set(members(cid))
        if phase == "race":
            return {s["uid"] for s in slips(cid, "class") if s["state"] == "accepted"}
        return {s["uid"] for s in slips(cid, SLIP_PHASES[phase])}

    def allowed(r, kind):
        """Могут ли повторяться классы (расы) в этом круге: правило замирает в момент перемешивания."""
        rules = info(r).get("rules") or {}
        if kind in rules:
            return bool(rules[kind])
        c = db().execute("SELECT * FROM campaigns WHERE id = ?", (r["cid"],)).fetchone()
        return session_zero.settings(c)[kind + "_repeat"]

    def reveal_left(r):
        """Сколько секунд телевизор ещё раскрывает записки: до конца Мастер их не трогает."""
        d, kind = info(r), SLIP_PHASES.get(r["phase"])
        opened = (d.get("opened") or {}).get(kind)
        if r["phase"] not in OPEN or not opened:
            return 0
        n = (d.get("count") or {}).get(kind, 0)
        return max(0.0, opened + (SHUFFLE_MS + n * REVEAL_STEP_MS) / 1000 - time.time())

    def lot_held(r):
        """Места записок, чей жребий телевизор ещё тянет: их авторам исход пока не показан."""
        ev = info(r).get("event") or {}
        if ev.get("type") == "lot" and time.time() - ev.get("at", 0) < LOT_MS / 1000:
            return set(ev.get("pos") or [])
        return set()

    def folds(r, kind):
        """Кто в этом складывании уже сложил записку. Знает только сервер: страницам — лишь счёт."""
        got = (info(r).get("folds") or {}).get(kind) or []
        return {u for u in got if isinstance(u, int)}

    def folds_reset(r, kind):
        return dict(info(r).get("folds") or {}, **{kind: []})

    def folding(r, kind):
        """Идёт складывание: на раскрытом столе пустует место, а экран уже доиграл раскрытие и жребий."""
        if r["phase"] not in OPEN or reveal_left(r) > 0 or lot_held(r):
            return False
        return any(s["pos"] is not None and s["state"] in WAIT for s in slips(r["cid"], kind))

    def land(r, kind):
        """Новые записки — на стол, разом и по случайным из пустых мест: по месту не понять, чья. Возвращает их места."""
        rows = [s for s in slips(r["cid"], kind) if s["pos"] is not None and s["state"] in WAIT]
        new = [s for s in rows if s["state"] == "folded"]
        places = [s["pos"] for s in rows]
        secrets.SystemRandom().shuffle(places)
        for s, pos in zip(new + [s for s in rows if s["state"] != "folded"], places):
            db().execute("UPDATE zero_slip SET pos = ?, state = ? WHERE id = ?", (pos, "thrown" if s["state"] == "folded" else s["state"], s["id"]))
        return sorted(places[:len(new)])

    def fold(r, kind, uid):
        """Игрок сложил записку. Сложили все за столом — новые записки ложатся на стол."""
        done = folds(r, kind) | {uid}
        if done >= expected(r):
            write(r, event={"type": "land", "pos": land(r, kind)}, folds=folds_reset(r, kind))
        else:
            write(r, folds=dict(info(r).get("folds") or {}, **{kind: sorted(done)}))

    def conflicts(rows):
        """Совпавшие записки на столе: значение → строки. Совпадение есть, пока хоть одна из них не решена."""
        groups = {}
        for s in rows:
            if s["pos"] is not None and s["state"] in ON_TABLE:
                groups.setdefault(top(s["kind"], s["value"]), []).append(s)
        return {v: g for v, g in groups.items() if len(g) > 1 and any(s["state"] == "thrown" for s in g)}

    def back_of(s):
        try:
            got = json.loads(s["back"] or "[]")
        except ValueError:
            got = []
        return [v for v in got if isinstance(v, str)] if isinstance(got, list) else []

    def blocked(r, kind, uid):
        """Что этому игроку сейчас не выбрать: {значение: почему}. Занятое — только когда записки уже на столе."""
        out, mine = {}, slip_of(r["cid"], kind, uid)
        own = top(kind, mine["value"]) if mine is not None and mine["state"] in ON_TABLE else None     # своя записка на столе — не «занято»
        if r["phase"] in OPEN and not allowed(r, kind) and reveal_left(r) <= 0:     # пока экран раскрывает — чужих слов не выдаём
            for s in slips(r["cid"], kind):
                if s["uid"] != uid and s["pos"] is not None and s["state"] in ON_TABLE and top(kind, s["value"]) != own:
                    out.update(dict.fromkeys(race_copy.group(s["value"]) if kind == "race" else [s["value"]], "занято"))
        for v in back_of(mine) if mine else []:
            out[v] = "вернул Мастер"
        return out

    # ---------- герой: замок записок и занятое ----------
    def lock(cid, uid):
        """Класс и раса, вписанные записками: {class, race, subrace} или None. Действует, пока идёт создание героев."""
        r = active(cid)
        if r is None or r["phase"] in SLIP_PHASES:
            return None
        out = {}
        for s in db().execute("SELECT * FROM zero_slip WHERE cid = ? AND uid = ? AND state = 'accepted'", (cid, uid)):
            if s["kind"] == "class":
                out["class"] = s["value"]
            else:
                out["race"], out["subrace"] = s["value"], s["sub"]
        return out or None

    def taken(cid, kind, uid):
        """Занятые классы (основные расы) кампании для героя игрока uid: живые герои других игроков и их принятые записки."""
        out, key = set(), "class" if kind == "class" else "race"
        for row in db().execute(
                "SELECT ch.data FROM characters ch JOIN users u ON u.id = ch.owner_id WHERE ch.campaign_id = ?"
                " AND ch.status = 'alive' AND u.is_admin = 0 AND ch.owner_id != ?", (cid, uid)):
            try:
                value = json.loads(row["data"]).get(key)
            except ValueError:
                value = None
            if value:
                out.add(value)
        if active(cid) is not None:
            out.update(s["value"] for s in slips(cid, kind) if s["uid"] != uid and s["state"] == "accepted")
        return {top(kind, v) for v in out}

    def waits(cid, uid):
        """Идут записки, и этот игрок в них участвует: конструктор героя ему пока закрыт."""
        r = active(cid)
        return bool(r is not None and r["phase"] in SLIP_PHASES and plays(r, uid))

    def constructor(campaigns, uid, admin):
        """Что конструктору героя знать о нулевой сессии: {номер кампании: {lock, taken}}. Мастеру — ничего: он не связан."""
        out = {}
        if admin:
            return out
        for c in campaigns:
            z, item, held = session_zero.settings(c), {}, lock(c["id"], uid)
            if held:
                item["lock"] = held
                if active(c["id"])["phase"] == "room":       # телевизор показывает, на каком этапе пути герой
                    item["stage"] = url_for("zero_stage", cid=c["id"])
            busy = {kind: sorted(taken(c["id"], kind, uid)) for kind in KINDS if not z[kind + "_repeat"]}
            if any(busy.values()):
                item["taken"] = busy
            if item:
                out[str(c["id"])] = item
        return out

    def hero_refusal(c, uid, data, new):
        """Почему лист игрока нельзя сохранить (записки, занятое) — или пустая строка."""
        held = lock(c["id"], uid) or {}
        if "class" in held and data.get("class") != held["class"]:
            return "Класс выбран запиской нулевой сессии: изменить его может только Мастер."
        if "race" in held and (data.get("race") != held["race"] or (data.get("subrace") or "") != held["subrace"]):
            return "Раса выбрана запиской нулевой сессии: изменить её может только Мастер."
        if new:
            z = session_zero.settings(c)
            if not z["class_repeat"] and "class" not in held and data.get("class") in taken(c["id"], "class", uid):
                return "Этот класс в отряде уже занят: в кампании классы не повторяются."
            if not z["race_repeat"] and "race" not in held and top("race", data.get("race")) in taken(c["id"], "race", uid):
                return "Эта раса в отряде уже занята: в кампании расы не повторяются."
        return ""

    def master_saved(cid, owner_id, data):
        """Мастер сохранил героя участника: записки идут за листом, иначе замок вернул бы игроку прежние класс и расу."""
        if not owner_id or active(cid) is None:
            return
        if data.get("class") in dnd_data.CLASSES_BY_ID:
            db().execute("UPDATE zero_slip SET value = ? WHERE cid = ? AND uid = ? AND kind = 'class' AND state = 'accepted'",
                         (data["class"], cid, owner_id))
        if data.get("race") in dnd_data.RACES_BY_ID:
            db().execute("UPDATE zero_slip SET value = ?, sub = ? WHERE cid = ? AND uid = ? AND kind = 'race' AND state = 'accepted'",
                         (data["race"], data.get("subrace") or "", cid, owner_id))

    def home(uid):
        """Кампания, где у игрока сейчас идёт нулевая сессия: туда ведёт главная страница. Нет такой — None."""
        row = db().execute(
            "SELECT z.cid FROM zero_run z JOIN campaign_members m ON m.campaign_id = z.cid"
            " WHERE m.user_id = ? AND z.phase != 'done' ORDER BY z.started DESC LIMIT 1", (uid,)).fetchone()
        return row[0] if row else None

    # ---------- состояние для страниц ----------
    def level_of(cid):
        """Стартовый уровень героев — тот же, что в настройках кампании: второго числа у нулевой сессии нет."""
        return a.campaign_rules(cid)["start_level"]

    def hero_state(cid, uid):
        """Как дела у героя игрока в этой кампании: new → started → draft / rework → pending → approved."""
        ch = db().execute("SELECT id, name, approval, approval_note, data FROM characters WHERE campaign_id = ? AND owner_id = ?"
                          " ORDER BY id DESC LIMIT 1", (cid, uid)).fetchone()
        if ch is not None:
            out = {"state": ch["approval"], "name": ch["name"], "note": ch["approval_note"],
                   "url": url_for("character_view", cid=ch["id"]), "edit": url_for("character_edit", cid=ch["id"])}
            level, start = json.loads(ch["data"] or "{}").get("level") or 1, level_of(cid)
            if level != start:          # Мастер сменил уровень, когда герой уже собран: turntables/level_start.py
                wait = a.pending_levelup(ch["id"])
                out["gap"] = {"level": level, "start": start, "kind": "low" if level < start else "high", "id": ch["id"],
                              "up": url_for("levelup", lid=wait["id"]) if wait is not None and wait["target"] else ""}
            return out
        draft = db().execute("SELECT name, campaign_id FROM character_drafts WHERE owner_id = ?", (uid,)).fetchone()
        new = url_for("character_edit", campaign=cid)
        if draft is not None and draft["campaign_id"] in (cid, None):
            return {"state": "started", "name": draft["name"], "url": new}
        return {"state": "new", "url": new}

    def player_state(c, uid):
        cid, r = c["id"], run(c["id"])
        if r is None or r["phase"] == "done":
            return {"phase": "done", "rev": r["rev"] if r is not None else 0}
        phase, kind = r["phase"], SLIP_PHASES.get(r["phase"])
        out = {"phase": phase, "rev": r["rev"], "kind": kind, "plays": plays(r, uid), "sealed": {}, "level": level_of(cid)}
        for k in KINDS:
            s = slip_of(cid, k, uid)
            if s is not None and s["state"] == "accepted":
                out["sealed"][k] = {"value": s["value"], "sub": s["sub"], "label": label(k, s["value"], s["sub"])}
        if kind:
            who, rows = expected(r), slips(cid, kind)
            out.update(total=len(who), turn=uid in who, vessel=vessel(c, r), round=(info(r).get("round") or {}).get(kind, 1),
                       thrown=sum(1 for s in rows if s["state"] in ON_TABLE))
            if out["turn"]:
                s = slip_of(cid, kind, uid)
                state = s["state"] if s is not None else "none"
                if s is not None and s["pos"] in lot_held(r) and state in ("accepted", "burnt"):
                    state = "thrown"        # жребий ещё на экране: планшет узнаёт исход вместе со столом
                out["me"] = {"state": state, "value": s["value"] if s is not None else "", "sub": s["sub"] if s is not None else "",
                             "label": label(kind, s["value"], s["sub"]) if s is not None else "",
                             "need": state in (NEED if phase in OPEN else NEED + ("none",)), "blocked": blocked(r, kind, uid)}
                if folding(r, kind):        # складывают все: у кого выбор остался — свою же записку, одним нажатием
                    done = folds(r, kind)
                    out["fold"] = {"done": len(done & who), "total": len(who)}
                    out["me"].update(fold=uid not in done and state not in NEED, folded=uid in done)
        if not kind or not out["plays"]:
            out["hero"] = hero_state(cid, uid)
        return out

    def gm_state(c):
        cid, r = c["id"], run(c["id"])
        z = session_zero.settings(c)
        out = {"phase": r["phase"] if r is not None else "none", "rev": r["rev"] if r is not None else 0,
               "members": len(members(cid)), "mystery": z["mystery"], "level": level_of(cid)}
        if r is None or r["phase"] == "done":
            return out
        phase, kind = r["phase"], SLIP_PHASES.get(r["phase"])
        out["strip"] = sorted(label("class", s["value"]) for s in slips(cid, "class") if s["state"] == "accepted") \
            if phase not in ("class", "class_open") else []
        if kind:
            rows = slips(cid, kind)
            out.update(kind=kind, total=len(expected(r)), vessel=vessel(c, r), round=(info(r).get("round") or {}).get(kind, 1),
                       thrown=sum(1 for s in rows if s["state"] in ON_TABLE), forbid=not allowed(r, kind))
            if phase in OPEN:
                table, groups = [s for s in rows if s["pos"] is not None], conflicts(rows) if out["forbid"] else {}
                out.update(
                    slips=[{"pos": s["pos"], "state": s["state"] if s["state"] in ON_TABLE else "empty",
                            "value": top(kind, s["value"]) if s["state"] in ON_TABLE else "",
                            "label": label(kind, s["value"], s["sub"]) if s["state"] in ON_TABLE else "",
                            "clash": top(kind, s["value"]) in groups and s["state"] in ON_TABLE} for s in table],
                    rows=rows_for(len(table)),
                    groups=[{"value": v, "label": label(kind, v), "pos": sorted(s["pos"] for s in g)} for v, g in sorted(groups.items())],
                    waiting=sum(1 for s in table if s["state"] in WAIT),
                    can_next=bool(table) and all(s["state"] == "accepted" for s in table),
                    reveal=round(reveal_left(r), 1))
                if folding(r, kind):        # сколько сложили и сколько новых записок готово — без того, чьи они
                    who = expected(r)
                    out["fold"] = {"done": len(folds(r, kind) & who), "total": len(who), "ready": sum(1 for s in table if s["state"] == "folded")}
        else:
            out["heroes"] = heroes(cid)
        return out

    def seat(cid, person, mystery):
        """Место игрока в комнате: чем он занят и сколько делений пути пройдено. Героя место не называет."""
        state = hero_state(cid, person["id"])["state"]
        row = db().execute("SELECT * FROM zero_stage WHERE cid = ? AND uid = ?", (cid, person["id"])).fetchone()
        at, top = SECTIONS.get(row["sec"]) if row is not None else None, row["top"] if row is not None else 0
        if state == "approved":
            done, step, icon = DIVISIONS, "", ""
        elif state == "pending":
            done, step, icon = DIVISIONS, "Ждёт Мастера", "scroll"
        elif state == "rework":       # деление откатывается: герой снова в работе
            done, step, icon = DIVISIONS - 1, "Переделывает", "redo"
        elif state == "draft":        # лист сохранён, но Мастеру ещё не отправлен
            done, step, icon = len(STAGES), "Перечитывает лист", "journal"
        elif at is None:
            done, step, icon = 0, "Собирается с мыслями", "world"
        else:
            done, step, icon = max(top, at[0]), STAGES[at[0]] if mystery else at[1], STAGE_ICONS[at[0]]
        known = db().execute("SELECT * FROM ritual_seat WHERE uid = ? ORDER BY id DESC", (person["id"],)).fetchone()
        return {"name": person["username"], "gender": ritual_live.seat_gender(known) if known is not None else people_names.gender(person["username"]),
                "step": step, "icon": icon, "done": done, "ready": state == "approved"}

    def vessel(c, r):
        """Куда бросают записки на этом проведении: «Случайно» выбирает один раз и держится до следующего."""
        return session_zero.pick(session_zero.settings(c)["vessel"], session_zero.VESSELS, "vessel", c["id"], r["started"])

    def room_state(c, r):
        """Комната создания героев для телевизора (static/zero-room.js): места игроков и общий знак."""
        cid, z, sign = c["id"], session_zero.settings(c), (c["sign"] if "sign" in c.keys() else "") or ""
        out = {"phase": r["phase"], "rev": r["rev"], "title": a.campaign_title(c),
               "room": session_zero.pick(z["room"], session_zero.hero_rooms(), "room", cid, r["started"]), "sign_id": sign,
               "sign_def": ritual_live.drawn_signs(db(), sign), "divisions": DIVISIONS,
               "players": [dict(seat(cid, p, z["mystery"]), id=f"s{n}") for n, p in enumerate(party(cid))]}
        if r["phase"] == "cards":
            out.update(since=int((time.time() - (info(r).get("cards_at") or 0)) * 1000), out_ms=ROOM_OUT_MS)
        return out

    def tv_state(c):
        """Нулевая сессия для телевизора. Записки (static/zero-scene.js): до перемешивания — только счёт, после — слова
        по местам; авторов нет, записка известна экрану по месту на столе. Потом — комната создания героев."""
        if c is not None:
            advance(c["id"])
        r = active(c["id"]) if c is not None else None
        kind = SLIP_PHASES.get(r["phase"]) if r is not None else None
        if r is not None and r["phase"] in ("room", "cards"):
            return room_state(c, r)
        if not kind:
            return {"phase": r["phase"], "rev": r["rev"]} if r is not None else None
        cid, d, rows = c["id"], info(r), slips(c["id"], kind)
        out = {"phase": r["phase"], "rev": r["rev"], "kind": kind, "title": a.campaign_title(c),
               "sign": str(app.jinja_env.globals["camp_sign"](c)),       # знак кампании — картинкой, как в шаблонах
               "vessel": vessel(c, r),
               "total": len(expected(r)), "thrown": sum(1 for s in rows if s["state"] in ON_TABLE),
               "round": (d.get("round") or {}).get(kind, 1), "level": level_of(cid),
               "strip": sorted(label("class", s["value"]) for s in slips(cid, "class") if s["state"] == "accepted") if kind == "race" else [],
               "event": {k: v for k, v in (d.get("event") or {}).items() if k in ("n", "type", "pos", "win", "kind")} or None}
        if r["phase"] in OPEN:
            table, forbid = [s for s in rows if s["pos"] is not None], not allowed(r, kind)
            groups = conflicts(rows) if forbid else {}
            out.update(
                forbid=forbid, rows=rows_for(len(table)),
                slips=[{"pos": s["pos"], "state": s["state"] if s["state"] in ON_TABLE else "empty",
                        "label": label(kind, s["value"], s["sub"]) if s["state"] in ON_TABLE else "",
                        "clash": top(kind, s["value"]) in groups and s["state"] in ON_TABLE} for s in table],
                groups=[sorted(s["pos"] for s in g) for _v, g in sorted(groups.items())], fold=folding(r, kind),
                since=int((time.time() - ((d.get("opened") or {}).get(kind) or 0)) * 1000),
                shuffle_ms=SHUFFLE_MS, step_ms=REVEAL_STEP_MS, lot_ms=LOT_MS)
        return out

    def heroes(cid):
        """Создание героев глазами Мастера: участник и как далеко его герой. Что было на его записках — не называется."""
        out = []
        for row in db().execute(
                "SELECT DISTINCT u.id, u.username FROM zero_slip s JOIN users u ON u.id = s.uid WHERE s.cid = ?"
                " AND s.kind = 'class' AND s.state = 'accepted' ORDER BY u.username COLLATE NOCASE", (cid,)):
            h = hero_state(cid, row["id"])
            out.append({"player": row["username"], "state": h["state"], "name": h.get("name") or "",
                        "url": h["url"] if h["state"] not in ("new", "started") else "",
                        "gap": dict(h["gap"], up=bool(h["gap"]["up"]), to=url_for("hero_to_start", cid=h["gap"]["id"])) if h.get("gap") else None})
        return out

    # ---------- страницы ----------
    def locked():
        try:
            db().execute("BEGIN IMMEDIATE")
        except Exception:       # запись в этом запросе уже начата — она и держит базу
            pass

    @app.route("/campaign/<int:cid>/zero")
    @a.login_required
    def zero_page(cid):
        c = a.get_campaign(cid)
        uid = a.current_user()["id"]
        if a.is_admin():
            return render_template("zero_gm.html", c=c, state=gm_state(c), zero=session_zero.settings(c))
        if cid not in a.member_campaign_ids():
            abort(403)
        if active(cid) is None:
            return redirect(url_for("index"))
        return render_template("zero_player.html", c=c, state=player_state(c, uid), options=options(a.campaign_rules(cid)))

    @app.route("/campaign/<int:cid>/zero/state")
    @a.login_required
    def zero_state(cid):
        c = a.get_campaign(cid)
        advance(cid)
        if a.is_admin():
            return jsonify(gm_state(c))
        if cid not in a.member_campaign_ids():
            abort(403)
        return jsonify(player_state(c, a.current_user()["id"]))

    @app.route("/campaign/<int:cid>/zero/stage", methods=["POST"])
    @a.login_required
    def zero_stage(cid):
        """Конструктор героя сообщает, какой раздел игрок читает: по нему комната на телевизоре ведёт его место."""
        a.get_campaign(cid)
        uid, sec = a.current_user()["id"], request.form.get("sec", "")
        r = active(cid)
        if sec not in SECTIONS:
            abort(400)
        if r is None or r["phase"] != "room" or uid not in {p["id"] for p in party(cid)}:
            return jsonify(ok=False)
        db().execute("INSERT INTO zero_stage (cid, uid, sec, top, at) VALUES (?, ?, ?, ?, ?) ON CONFLICT(cid, uid) DO UPDATE SET"
                     " sec = excluded.sec, top = MAX(top, excluded.top), at = excluded.at", (cid, uid, sec, SECTIONS[sec][0], time.time()))
        db().commit()
        return jsonify(ok=True)

    def refuse(text, code=409):
        db().rollback()
        return jsonify(error=text), code

    @app.route("/campaign/<int:cid>/zero/slip", methods=["POST"])
    @a.login_required
    def zero_slip(cid):
        """Игрок бросает записку (throw), достаёт её из чаши, пока не перемешали (take), или складывает свою же,
        когда на столе пустует место (fold)."""
        c, uid = a.get_campaign(cid), a.current_user()["id"]
        if a.is_admin() or cid not in a.member_campaign_ids():
            abort(403)
        locked()
        r = active(cid)
        kind = SLIP_PHASES.get(r["phase"]) if r is not None else None
        if not kind or uid not in expected(r):
            return refuse("Сейчас записки не принимаются.")
        mine, opened = slip_of(cid, kind, uid), r["phase"] in OPEN
        if request.form.get("action") == "take":
            if opened or mine is None or mine["state"] != "thrown":
                return refuse("Записку уже не достать: записки перемешали.")
            db().execute("UPDATE zero_slip SET state = 'draft' WHERE id = ?", (mine["id"],))
            write(r, event={"type": "take"})
            db().commit()
            return jsonify(player_state(c, uid))
        if request.form.get("action") == "fold":
            if not folding(r, kind):
                return refuse("Складывать сейчас нечего.")
            if mine is None or mine["state"] in NEED:
                return refuse("Сначала выберите новую записку.")
            if uid in folds(r, kind):
                return refuse("Ваша записка уже сложена.")
            fold(r, kind, uid)
            db().commit()
            return jsonify(player_state(c, uid))
        value, sub = request.form.get("value", ""), request.form.get("sub", "")
        if not valid(kind, value, sub):
            return refuse("Такой записки не бывает: выберите " + ("класс" if kind == "class" else "расу и её разновидность") + ".", 400)
        if kind == "class" and book_rules.class_off(a.campaign_rules(cid), value):
            return refuse("Этот класс Мастер в кампании выключил: выберите другой.", 400)
        if kind == "race" and book_rules.race_off(a.campaign_rules(cid), value, sub):
            return refuse("Эту расу Мастер в кампании выключил: выберите другую.", 400)
        if opened and mine is not None and mine["state"] == "folded":
            return refuse("Новая записка уже сложена: она ляжет на стол, когда сложат все.")
        if opened and (mine is None or mine["state"] not in ("burnt", "returned")):
            return refuse("Ваша записка уже на столе.")
        if opened and not folding(r, kind):
            return refuse("Экран ещё тянет жребий.")
        if not opened and mine is not None and mine["state"] == "thrown":
            return refuse("Вы уже бросили записку. Чтобы переписать, сначала достаньте её.")
        why = blocked(r, kind, uid).get(value)
        if why:
            return refuse("Это выбрать нельзя: " + why + ".")
        if mine is None:
            db().execute("INSERT INTO zero_slip (cid, kind, uid, value, sub, state) VALUES (?, ?, ?, ?, ?, 'thrown')", (cid, kind, uid, value, sub))
        else:       # на раскрытом столе новая записка сложена и ждёт остальных: ляжет, когда сложат все
            db().execute("UPDATE zero_slip SET value = ?, sub = ?, state = ? WHERE id = ?", (value, sub, "folded" if opened else "thrown", mine["id"]))
        if opened:
            fold(r, kind, uid)
        else:
            write(r, event={"type": "throw"})
        db().commit()
        return jsonify(player_state(c, uid))

    @app.route("/campaign/<int:cid>/zero/gm", methods=["POST"])
    @a.admin_required
    def zero_gm(cid):
        """Решения Мастера: level (стартовый уровень героев), start, shuffle, accept, accept_all, return, reroll, lot, force, land, next, finish, reset."""
        c, act = a.get_campaign(cid), request.form.get("action", "")
        locked()
        r = run(cid)
        if act == "level":          # можно в любой миг: до записок, во время них и когда героев уже собирают
            level = request.form.get("level", type=int)
            if level is None or not 1 <= level <= 20:
                return refuse("Уровень — от 1 до 20.", 400)
            if level != level_of(cid):
                db().execute("UPDATE campaigns SET start_level = ? WHERE id = ?", (level, cid))
                if r is not None:
                    write(r)
                a.bump(cid)
                g.pop("_camp_rules", None)          # настройки кампании помнятся на время запроса
                a._PROBLEM_CACHE.clear()            # а проверка листа — до правки героя: уровень в ней уже другой
        elif act == "start":
            if r is not None and r["phase"] != "done":
                return refuse("Нулевая сессия уже идёт.")
            wipe(cid)
            start(cid)
        elif r is None:
            return refuse("Нулевая сессия ещё не начата.")
        elif act == "reset":        # всё заново: записки выброшены, чаша пуста
            wipe(cid)
            start(cid)
        elif act == "finish":
            finish(cid)
        elif r["phase"] == "done":
            return refuse("Нулевая сессия уже окончена.")
        else:
            phase, kind = r["phase"], SLIP_PHASES.get(r["phase"])
            if not kind:
                return refuse("Записки уже разобраны.")
            rows = slips(cid, kind)
            if act == "shuffle":
                if phase in OPEN:
                    return refuse("Чашу уже перемешали.")
                thrown = [s for s in rows if s["state"] == "thrown"]
                if not thrown:
                    return refuse("Пока не брошено ни одной записки.")
                db().execute("DELETE FROM zero_slip WHERE cid = ? AND kind = ? AND state != 'thrown'", (cid, kind))
                order = list(range(len(thrown)))
                secrets.SystemRandom().shuffle(order)
                for s, pos in zip(thrown, order):
                    db().execute("UPDATE zero_slip SET pos = ? WHERE id = ?", (pos, s["id"]))
                d = info(r)
                write(r, kind + "_open", event={"type": "shuffle", "kind": kind}, folds=folds_reset(r, kind),
                      rules=dict(d.get("rules") or {}, **{kind: session_zero.settings(c)[kind + "_repeat"]}),
                      opened=dict(d.get("opened") or {}, **{kind: time.time()}),
                      count=dict(d.get("count") or {}, **{kind: len(thrown)}))
            elif phase not in OPEN:
                return refuse("Сначала перемешайте записки.")
            elif reveal_left(r) > 0:
                return refuse("Записки ещё раскрываются на экране.")
            else:
                forbid = not allowed(r, kind)
                groups = conflicts(rows) if forbid else {}
                at = {s["pos"]: s for s in rows if s["pos"] is not None}
                pos, value = request.form.get("pos", type=int), request.form.get("value", "")
                if act == "accept":
                    s = at.get(pos)
                    if s is None or s["state"] != "thrown":
                        return refuse("Этой записки на столе уже нет.")
                    if top(kind, s["value"]) in groups:
                        return refuse("Эта записка совпала с другой: решите совпадение — перебросить, жребий или принять всё равно.")
                    db().execute("UPDATE zero_slip SET state = 'accepted' WHERE id = ?", (s["id"],))
                    write(r, event={"type": "accept", "pos": [pos]})
                elif act == "accept_all":
                    ok = [s for s in rows if s["pos"] is not None and s["state"] == "thrown" and top(kind, s["value"]) not in groups]
                    if not ok:
                        return refuse("Принимать нечего: остались только совпавшие записки." if groups else "Все записки уже приняты.")
                    db().executemany("UPDATE zero_slip SET state = 'accepted' WHERE id = ?", [(s["id"],) for s in ok])
                    write(r, event={"type": "accept", "pos": sorted(s["pos"] for s in ok)})
                elif act == "return":
                    s = at.get(pos)
                    if s is None or s["state"] not in ON_TABLE:
                        return refuse("Этой записки на столе уже нет.")
                    db().execute("UPDATE zero_slip SET state = 'returned', back = ? WHERE id = ?",
                                 (json.dumps(sorted(set(back_of(s)) | {s["value"]})), s["id"]))
                    write(r, event={"type": "return", "pos": [pos]}, folds=folds_reset(r, kind))      # складывают заново все
                elif act == "reroll":       # весь круг заново, все игроки: иначе было бы видно, кто совпал
                    db().execute("UPDATE zero_slip SET state = 'draft', pos = NULL, back = '[]' WHERE cid = ? AND kind = ?", (cid, kind))
                    d = info(r)
                    write(r, kind, event={"type": "reroll", "kind": kind}, folds=folds_reset(r, kind),
                          round=dict(d.get("round") or {}, **{kind: (d.get("round") or {}).get(kind, 1) + 1}))
                elif act in ("lot", "force"):
                    group = groups.get(value)
                    if not group:
                        return refuse("Этого совпадения на столе уже нет.")
                    if act == "force":
                        db().executemany("UPDATE zero_slip SET state = 'accepted' WHERE id = ?", [(s["id"],) for s in group])
                        write(r, event={"type": "force", "pos": sorted(s["pos"] for s in group)})
                    else:
                        win = secrets.choice(group)
                        for s in group:
                            db().execute("UPDATE zero_slip SET state = ? WHERE id = ?", ("accepted" if s["id"] == win["id"] else "burnt", s["id"]))
                        write(r, event={"type": "lot", "pos": sorted(s["pos"] for s in group), "win": win["pos"]}, folds=folds_reset(r, kind))
                elif act == "land":     # не ждать, пока сложат все: кто-то отошёл от стола
                    if not folding(r, kind):
                        return refuse("Складывать сейчас нечего.")
                    if not any(s["state"] == "folded" for s in rows):
                        return refuse("Новых записок пока нет: их ещё выбирают.")
                    write(r, event={"type": "land", "pos": land(r, kind)}, folds=folds_reset(r, kind))
                elif act == "next":
                    if not rows or any(s["state"] != "accepted" for s in rows):
                        return refuse("Сначала примите все записки.")
                    write(r, "race" if kind == "class" else "room", event={"type": "next", "kind": kind})
                else:
                    abort(400)
        db().commit()
        return jsonify(gm_state(c))

    a.zero_run, a.zero_active, a.zero_start, a.zero_finish, a.zero_home = run, active, start, finish, home
    a.zero_after_ritual, a.zero_tv = after_ritual, tv_state
    a.zero_waits, a.zero_constructor, a.zero_hero_refusal, a.zero_master_saved = waits, constructor, hero_refusal, master_saved
    a.zero_lock = lock
    app.jinja_env.globals["zero_phase"] = lambda cid: (run(cid) or {"phase": None})["phase"]
