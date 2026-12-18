"""Голосование отряда: «Куда идём?» с вариантами.

Мастер на «Отряде» задаёт вопрос и от двух до шести вариантов. У каждого игрока открывается окно с вариантами
(static/vote.js): один голос на игрока, до закрытия его можно поменять. На телевизоре — вопрос и столбики, которые
растут по мере голосов. Мастер закрывает голосование (итог уходит в лог и на экраны) или отменяет его (без следа).

Что решено здесь:
  * счёт открыт всем: столбики на телевизоре видны с первого голоса, тот же счёт — на телефонах;
  * кто за что голосовал — тайна, пока Мастер при запуске не отметил «Показывать, кто за что»;
    кто уже проголосовал, а кто ещё думает, Мастер видит всегда;
  * ничья: победителя нет, в логе и на экранах — «Ничья», решает Мастер;
  * голос — один на игрока (не на героя); Мастер и телевизор не голосуют.

Подключение: party_vote.install(модуль app) в конце app.py. Состояние уходит опросом: /live (ключ vote) и /tv/state.
"""
import json
from datetime import datetime

from flask import abort, request

SCHEMA = """
CREATE TABLE IF NOT EXISTS party_votes (           -- голосование отряда
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    question    TEXT NOT NULL,
    options     TEXT NOT NULL DEFAULT '[]',        -- варианты: список строк
    open_names  INTEGER NOT NULL DEFAULT 0,        -- 1 — всем видно, кто за что
    status      TEXT NOT NULL DEFAULT 'open',      -- open | closed | cancelled
    created_at  TEXT NOT NULL,
    closed_at   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS party_votes_campaign ON party_votes (campaign_id, status);
CREATE TABLE IF NOT EXISTS party_vote_ballots (    -- голоса: один на игрока, повторный заменяет прежний
    vote_id INTEGER NOT NULL REFERENCES party_votes(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL,
    choice  INTEGER NOT NULL,                      -- номер варианта с нуля
    PRIMARY KEY (vote_id, user_id)
);
"""
MIN_OPTIONS, MAX_OPTIONS = 2, 6
Q_MAX, OPT_MAX = 120, 60
SHOW_RESULT = 25          # сколько секунд итог держится на экранах после закрытия
TS = "%Y-%m-%d %H:%M:%S"


def clean_text(value, limit):
    return " ".join((value or "").split())[:limit]


def clean_options(raw):
    """Варианты из формы: без пустых и повторов (регистр не важен), не длиннее OPT_MAX, не больше MAX_OPTIONS."""
    out, seen = [], set()
    for value in raw or []:
        text = clean_text(value, OPT_MAX)
        if not text or text.casefold() in seen:
            continue
        seen.add(text.casefold())
        out.append(text)
    return out[:MAX_OPTIONS]


def tally(n_options, votes):
    """Сколько голосов у каждого варианта."""
    counts = [0] * n_options
    for choice in (votes or {}).values():
        if 0 <= choice < n_options:
            counts[choice] += 1
    return counts


def winners(counts):
    """Номера вариантов с наибольшим числом голосов: один — победитель, несколько — ничья, пусто — никто не голосовал."""
    top = max(counts, default=0)
    return [i for i, n in enumerate(counts) if n == top] if top else []


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def result_text(question, options, counts, names=None):
    """Строка итога для лога. names — {номер варианта: [имена]} при открытом голосовании."""
    total, win = sum(counts), winners(counts)
    head = f"Голосование отряда «{question}»"
    if not total:
        return head + ": никто не проголосовал."

    def part(i):
        who = ", ".join((names or {}).get(i) or [])
        return f"«{options[i]}» — {counts[i]}" + (f" ({who})" if who else "")

    rest = [part(i) for i in sorted(range(len(options)), key=lambda i: -counts[i]) if i not in win and counts[i]]
    tail = (" Остальные: " + ", ".join(rest) + ".") if rest else ""
    if len(win) == 1:
        i = win[0]
        who = ", ".join((names or {}).get(i) or [])
        return (f"{head}: выбрано «{options[i]}» — {counts[i]} {plural(counts[i], 'голос', 'голоса', 'голосов')} из {total}"
                + (f" ({who})" if who else "") + "." + tail)
    return (f"{head}: ничья — " + " и ".join(f"«{options[i]}»" for i in win)
            + f", по {counts[win[0]]} {plural(counts[win[0]], 'голосу', 'голоса', 'голосов')}. Решает Мастер." + tail)


def install(a):
    app, get_db = a.app, a.get_db

    def voters(cid):
        """Игроки кампании: {id игрока: имена его живых героев}. От них ждём голоса."""
        out, nick = {}, {}
        for ch in a.load_characters("c.campaign_id = ? AND c.status = 'alive'", (cid,), everyone=True):
            if ch["owner_id"]:
                nick[ch["owner_id"]] = ch["owner"]
                names = out.setdefault(ch["owner_id"], [])
                if not ch["veiled"]:       # тайный герой (загадка) голос не подписывает: имена видят все и они идут в лог
                    names.append(ch["name"])
        return {uid: " и ".join(names) or nick[uid] or "игрок" for uid, names in out.items()}

    def may_vote(cid, uid):
        """Голосует игрок кампании: у него здесь герой или он приглашён в кампанию."""
        db = get_db()
        return bool(db.execute("SELECT 1 FROM characters WHERE campaign_id = ? AND owner_id = ? LIMIT 1", (cid, uid)).fetchone()
                    or db.execute("SELECT 1 FROM campaign_members WHERE campaign_id = ? AND user_id = ?", (cid, uid)).fetchone())

    def current(cid):
        """Идущее голосование кампании или только что закрытое (пока итог ещё на экранах)."""
        row = get_db().execute("SELECT * FROM party_votes WHERE campaign_id = ? AND status IN ('open', 'closed')"
                               " ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if row is None or row["status"] == "open":
            return row
        try:
            age = (datetime.now() - datetime.strptime(row["closed_at"], TS)).total_seconds()
        except (TypeError, ValueError):
            return None
        return row if age < SHOW_RESULT else None

    def ballots(vote_id):
        """Голоса: {id игрока: номер варианта}."""
        return {r["user_id"]: r["choice"] for r in get_db().execute(
            "SELECT user_id, choice FROM party_vote_ballots WHERE vote_id = ?", (vote_id,))}

    def names_by_option(votes, who):
        out = {}
        for uid, choice in votes.items():
            out.setdefault(choice, []).append(who.get(uid) or "игрок")
        return {i: sorted(v) for i, v in out.items()}

    def payload(cid, uid=None, admin=False):
        """Голосование для опроса: игроку (uid), Мастеру (admin) или телевизору (без того и другого). None — показывать нечего."""
        row = current(cid)
        if row is None:
            return None
        options = json.loads(row["options"])
        votes = ballots(row["id"])
        counts = tally(len(options), votes)
        who = voters(cid)
        closed = row["status"] == "closed"
        show_names = bool(row["open_names"])
        by_opt = names_by_option(votes, who) if show_names else {}
        win = winners(counts) if closed else []
        out = {"cid": cid, "id": row["id"], "key": f"vote-{row['id']}", "status": row["status"], "q": row["question"],
               "options": [{"t": t, "n": counts[i], "who": by_opt.get(i, [])} for i, t in enumerate(options)],
               "total": sum(counts), "voters": len(set(who) | set(votes)), "names": show_names,
               "win": win, "tie": len(win) > 1}
        if closed:
            out["left"] = max(1, SHOW_RESULT - int((datetime.now() - datetime.strptime(row["closed_at"], TS)).total_seconds()))
        if admin:
            out.update(admin=True, voted=sorted(n for u, n in who.items() if u in votes),
                       waiting=sorted(n for u, n in who.items() if u not in votes),
                       all_in=bool(who) and all(u in votes for u in who))
        elif uid is not None:
            out.update(mine=votes.get(uid), can_vote=not closed and may_vote(cid, uid))
        return out

    a.party_vote_payload = payload

    def live(cids, uid, admin):
        """Для /live: голосования кампаний, которые видит пользователь."""
        if not cids:
            return []
        rows = get_db().execute("SELECT DISTINCT campaign_id FROM party_votes WHERE status IN ('open', 'closed') AND campaign_id IN (%s)"
                                % ",".join("?" * len(cids)), list(cids)).fetchall()
        return [p for p in (payload(r["campaign_id"], uid, admin) for r in rows) if p]

    a.party_vote_live = live

    def answer(cid, error=None, uid=None, admin=False):
        if error:
            return {"ok": False, "error": error}, 400
        return {"ok": True, "vote": payload(cid, uid, admin)}

    @app.post("/campaign/<int:cid>/vote")
    @a.admin_required
    def party_vote(cid):
        """Мастер: start (вопрос q, варианты opt, names=1 — открыто), close (итог в лог), cancel (без следа)."""
        a.get_campaign(cid)
        db, f = get_db(), request.form
        action = f.get("action", "")
        row = db.execute("SELECT * FROM party_votes WHERE campaign_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if action == "start":
            question, options = clean_text(f.get("q"), Q_MAX), clean_options(f.getlist("opt"))
            if row is not None:
                return answer(cid, "Голосование уже идёт: сначала закройте или отмените его.")
            if not question:
                return answer(cid, "Впишите вопрос, например «Куда идём?».")
            if len(options) < MIN_OPTIONS:
                return answer(cid, "Нужно хотя бы два разных варианта.")
            db.execute("INSERT INTO party_votes (campaign_id, question, options, open_names, created_at) VALUES (?, ?, ?, ?, ?)",
                       (cid, question, json.dumps(options, ensure_ascii=False), 1 if f.get("names") == "1" else 0, a.now()))
            a.bump(cid)
        elif row is None:
            return answer(cid, "Голосование уже закрыто.")
        elif action == "close":
            options = json.loads(row["options"])
            votes = ballots(row["id"])
            counts = tally(len(options), votes)
            names = names_by_option(votes, voters(cid)) if row["open_names"] else None
            db.execute("UPDATE party_votes SET status = 'closed', closed_at = ? WHERE id = ?", (a.now(), row["id"]))
            a.log_event(cid, result_text(row["question"], options, counts, names), kind="scene")
        elif action == "cancel":
            db.execute("UPDATE party_votes SET status = 'cancelled', closed_at = ? WHERE id = ?", (a.now(), row["id"]))
            a.bump(cid)
        else:
            return answer(cid, "Неизвестная команда.")
        db.commit()
        return answer(cid, admin=True)

    @app.post("/campaign/<int:cid>/vote/cast")
    @a.login_required
    def party_vote_cast(cid):
        """Голос игрока: option — номер варианта с нуля. Повторный голос заменяет прежний."""
        a.get_campaign(cid)
        user = a.current_user()
        if a.is_admin() or a.is_spectator() or not may_vote(cid, user["id"]):
            abort(403)
        db = get_db()
        row = db.execute("SELECT * FROM party_votes WHERE campaign_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if row is None or str(row["id"]) != request.form.get("vote", str(row["id"])):
            return answer(cid, "Голосование уже закрыто.", uid=user["id"])
        choice = request.form.get("option", type=int)
        if choice is None or not 0 <= choice < len(json.loads(row["options"])):
            return answer(cid, "Такого варианта нет.", uid=user["id"])
        db.execute("INSERT INTO party_vote_ballots (vote_id, user_id, choice) VALUES (?, ?, ?)"
                   " ON CONFLICT(vote_id, user_id) DO UPDATE SET choice = excluded.choice", (row["id"], user["id"], choice))
        db.commit()
        return answer(cid, uid=user["id"])
