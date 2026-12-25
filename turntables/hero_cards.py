"""Карточки героев: представление отряда на телевизоре и раскрытие героя столу.

События лежат в hero_show (turntables/hero_veil.py): join — герой встал в отряд (открыто или под «?»), reveal — Мастер
показал героя столу, fight — героя раскрыл бой. Здесь — что из них получают телевизор (сцена static/hero-cards.js)
и планшеты игроков (static/hero-reveal.js).

Телевизор. Пока идёт комната создания героев, карточки вошедших ждут: финал комнаты выкладывает их колодой — всех подряд,
в порядке согласования, а при загадке вперемешку (zero_flow.cards_ms держит фазу cards, пока экран доиграет). После нулевой
сессии и в кампаниях без неё карточка вылетает сразу, как Мастер согласовал героя. Раскрытие («Показать столу», бой) —
та же сцена: карточка вылетает из своей ячейки в отряде, переворачивается и возвращается.

О тайном герое карточка не говорит ничего: у «?» есть только случайный ключ ячейки (hero_key) — ни имени, ни игрока.

Подключение: install(app_module) в конце app.py после hero_veil и zero_flow.
"""
import json
import random
import time

from flask import abort, flash, redirect, request, url_for
from turntables import multiclass, session_zero

TTL = 90               # секунд событие ждёт экран, который ещё не открыл страницу
REVEAL_TTL = 600       # раскрытого героя планшет покажет, даже если проснулся позже (один раз: static/hero-reveal.js)
CARD_MS = 6500         # одна карточка на экране: вылет, переворот, 4 секунды лицом, полёт в отряд (static/hero-cards.js)
ROOM_FADE_MS = 900     # комната гаснет (static/zero-room.js) — и только потом вылетает первая карточка
DECK_TAIL_MS = 1500


def install(a):
    app, db = a.app, a.get_db

    def info(r):
        try:
            d = json.loads(r["data"] or "{}")
        except (ValueError, TypeError):
            d = {}
        return d if isinstance(d, dict) else {}

    def heroes(ids):
        """Герои по номерам — как их знает Мастер: здесь решается, что из этого уйдёт наружу."""
        ids = sorted(set(ids))
        if not ids:
            return {}
        return {ch["id"]: ch for ch in a.load_characters("c.id IN (%s)" % ",".join("?" * len(ids)), ids, everyone=True)}

    def face(ch, full=False):
        """Лицо карточки: портрет, имя, раса и класс. full — ещё и описание внешности (карточка на планшете).
        Характеристик, заклинаний и снаряжения на карточке нет."""
        out = {"name": ch["name"], "race": ch["race_name"], "cls": multiclass.names(ch["calc"]), "letter": (ch["name"] or "?").strip()[:1].upper() or "?",
               "img": a.url_for("portrait_file", name=ch["portrait"]) if ch["portrait"] else ""}
        if full:
            look = ch["data"].get("appearance") if isinstance(ch["data"].get("appearance"), dict) else {}
            out["text"] = (look.get("description") or "").strip()
        return out

    def sign(c):
        """Знак кампании для рубашки карточки; своего знака нет — скрещённые мечи, как на заставке экрана."""
        mark = app.jinja_env.globals["camp_sign"](c) if c is not None else ""
        return str(mark or a.icon("u-combat"))

    def back(c):
        """Рубашка карточек кампании (session_zero.BACKS); «Случайно» — одна и та же на всю кампанию."""
        return session_zero.pick(session_zero.settings(c)["back"], session_zero.BACKS, "back", c["id"] if c is not None else 0)

    def card(key, kind, ch, veiled):
        """Карточка для экрана. veil — ключ ячейки «?», cell — ячейка героя в отряде (её нет, пока герой тайна)."""
        out = {"key": key, "kind": kind, "veil": a.hero_key(ch["id"]), "cell": None, "hero": None}
        if not veiled:
            out.update(cell=f"tv-pc-{ch['id']}", hero=face(ch))
        return out

    # ---------- колода финала нулевой сессии ----------
    def deck_rows(cid, r):
        """Кого представляет финал комнаты: герои участников нулевой сессии и все, кто встал в отряд, пока она шла."""
        people = {p["id"] for p in db().execute(
            "SELECT s.uid AS id FROM zero_slip s JOIN users u ON u.id = s.uid WHERE s.cid = ? AND s.kind = 'class'"
            " AND s.state = 'accepted' AND u.is_admin = 0", (cid,))}
        last = {row["character_id"]: row["id"] for row in db().execute(
            "SELECT character_id, MAX(id) AS id FROM hero_show WHERE campaign_id = ? AND kind = 'join' AND at >= ? GROUP BY character_id",
            (cid, r["started"] or 0))}
        rows = [row for row in db().execute(
            "SELECT c.id, c.owner_id, c.veiled FROM characters c JOIN users u ON u.id = c.owner_id WHERE c.campaign_id = ?"
            " AND c.joined = 1 AND c.status = 'alive' AND c.approval = 'approved' AND u.is_admin = 0", (cid,))
            if row["owner_id"] in people or row["id"] in last]
        rows.sort(key=lambda row: (last.get(row["id"], 0), row["id"]))        # порядок согласования
        if a.hero_mystery(cid):       # загадка: порядок случайный, но один и тот же для каждого опроса
            random.Random(f"deck:{cid}:{info(r).get('cards_at')}").shuffle(rows)
        return rows

    def deck(cid, r):
        rows = deck_rows(cid, r)
        known = heroes(row["id"] for row in rows)
        stamp = int(info(r).get("cards_at") or 0)
        return [card(f"deck-{stamp}-{a.hero_key(row['id'])}", "join", known[row["id"]], bool(row["veiled"])) for row in rows if row["id"] in known]

    def deck_ms(cid, r):
        """Сколько экран показывает колоду после финала комнаты."""
        n = len(deck_rows(cid, r))
        return ROOM_FADE_MS + n * CARD_MS + DECK_TAIL_MS if n else 0

    # ---------- телевизор ----------
    def stream(cid, since, kinds):
        return db().execute(
            "SELECT * FROM hero_show WHERE campaign_id = ? AND at >= ? AND kind IN (%s) ORDER BY id" % ",".join("?" * len(kinds)),
            (cid, since, *kinds)).fetchall()

    def tv(c):
        """Карточки для телевизора, в порядке вылета: {sign, back, list: [{key, kind, veil, cell, hero}]}; нечего показать — None."""
        if c is None:
            return None
        cid, r, now = c["id"], a.zero_run(c["id"]), time.time()
        phase = r["phase"] if r is not None else None
        out, kinds, held = [], ("join", "reveal", "fight"), 0
        if phase in ("room", "cards"):          # вошедших представит финал комнаты — все разом
            kinds = ("reveal", "fight")
            if phase == "cards":
                out += deck(cid, r)
        elif r is not None:                     # сыгранный финал заново не показываем
            held = info(r).get("cards_at") or 0
        rows = [e for e in stream(cid, now - TTL, kinds) if e["kind"] != "join" or e["at"] > held]
        known = heroes(e["character_id"] for e in rows)
        for e in rows:
            ch = known.get(e["character_id"])
            if ch is None:
                continue
            # join под «?» остаётся «?», даже если героя уже раскрыли: раскрытие — отдельная карточка следом
            veiled = e["kind"] == "join" and e["face"] == "veiled"
            if not veiled and ch["veiled"]:      # событие говорит «открыт», а герой всё ещё тайна — такого не показываем
                continue
            item = card(f"hs-{e['id']}", e["kind"], ch, veiled)
            if veiled and not ch["veiled"]:      # ячейки «?» уже нет: карточка сядет на место героя
                item["cell"] = f"tv-pc-{ch['id']}"
            out.append(item)
        if not out:
            return None
        return {"sign": sign(c), "back": back(c), "list": out}

    # ---------- планшеты ----------
    def live(cids, uid, admin):
        """Раскрытые герои для планшетов: reveal — карточка на весь экран, fight — короткая строка «В бою раскрыт».
        Мастеру не нужно: он сам и показал. mine — это герой самого игрока."""
        if admin or not cids:
            return None
        now, marks = time.time(), ",".join("?" * len(cids))
        rows = db().execute(
            "SELECT * FROM hero_show WHERE campaign_id IN (%s) AND kind IN ('reveal', 'fight') AND at >= ? ORDER BY id" % marks,
            (*cids, now - REVEAL_TTL)).fetchall()       # строка про бой ждёт, пока у игрока уйдёт заставка: срок общий
        if not rows:
            return None
        known, out, signs = heroes(e["character_id"] for e in rows), [], {}
        for e in rows:
            ch = known.get(e["character_id"])
            if ch is None or ch["veiled"]:
                continue
            if e["campaign_id"] not in signs:
                c = db().execute("SELECT * FROM campaigns WHERE id = ?", (e["campaign_id"],)).fetchone()
                signs[e["campaign_id"]] = {"sign": sign(c), "back": back(c)}
            out.append({"key": f"hs-{e['id']}", "kind": e["kind"], "hero": face(ch, full=True), "mine": ch["owner_id"] == uid, **signs[e["campaign_id"]]})
        return out or None

    # ---------- «Показать столу» ----------
    def hidden(cid):
        """Герои кампании, которых стол ещё не знает, — для кнопок «Показать столу». Только Мастеру."""
        if not cid or not a.is_admin():
            return []
        return [dict(r) for r in db().execute(
            "SELECT c.id, c.name, u.username AS owner FROM characters c LEFT JOIN users u ON u.id = c.owner_id"
            " WHERE c.campaign_id = ? AND c.veiled = 1 AND c.joined = 1 AND c.status != 'dead' ORDER BY c.name COLLATE NOCASE", (cid,))]

    @app.route("/character/<int:chid>/show", methods=["POST"])
    @a.admin_required
    def hero_show_table(chid):
        """Мастер показывает героя столу: с этой секунды его знают все. На экране карточка вылетает из отряда
        и переворачивается, у игроков открывается на весь экран. Когда угодно, у любого героя, без очереди."""
        row = db().execute("SELECT id, name, campaign_id FROM characters WHERE id = ?", (chid,)).fetchone()
        if row is None:
            abort(404)
        shown = a.hero_reveal(chid) is not None
        db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": shown}
        if shown:
            flash(f"«{row['name']}» показан столу: карточка на экране и у игроков.", "ok")
        else:
            flash(f"«{row['name']}» уже известен столу.", "info")
        nxt = request.form.get("next")
        return redirect(a.safe_next(nxt) if nxt else url_for("party", cid=row["campaign_id"]))

    app.jinja_env.globals["hero_hidden"] = hidden

    a.hero_cards_tv, a.hero_cards_live, a.hero_cards_deck_ms, a.hero_card_face = tv, live, deck_ms, face
