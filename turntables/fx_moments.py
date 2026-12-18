"""Сцены больших моментов стола (static/fx-moments.js): натуральные 20 и 1 на к20.

Игрок вписал в окне броска «20» или «1» — у него и на телевизоре идёт сцена: кость падает, кувыркается и встаёт
нужной гранью. Сайт ничего не бросает: сцена показывает уже вписанный и принятый сервером результат.

Как устроено: страница, записав бросок, сообщает об этом в /fx/natural (имя героя — как в окне броска). Сервер
проверяет, что это герой самого игрока (Мастер может вписать за любого героя), пишет событие для телевизора
(tv-nat20 / tv-nat1 — приставка «tv-»: остальным игрокам /live его не отдаёт) и возвращает то же событие странице —
она играет сцену сразу. Броски врагов и НПС сцену не вызывают. Окно броска атаки пишет событие само (combat_plus.py).

Подключение: install(app_module) в конце app.py.
"""
import json
import re

from flask import request


def clean(text, limit=60):
    """Подпись под сценой — одна короткая строка."""
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def install(a):
    app, get_db = a.app, a.get_db

    def natural(cid, n, who, what=""):
        """Сцена натуральной 20 или 1: событие для телевизора + то же событие для страницы, где вписан бросок.
        Тот же бросок, вписанный повторно в течение нескольких секунд, новую сцену не заводит."""
        db = get_db()
        kind = "nat20" if n == 20 else "nat1"
        data = {"who": clean(who), "what": clean(what)}
        last = db.execute("SELECT id, data FROM fx_events WHERE campaign_id = ? AND kind = ?"
                          " AND created_at >= datetime('now', 'localtime', '-6 seconds') ORDER BY id DESC LIMIT 1", (cid, "tv-" + kind)).fetchone()
        if last and json.loads(last["data"] or "{}") == data:
            fid = last["id"]
        else:
            a.fx_event(cid, "tv-" + kind, **data)
            fid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        return {"key": f"fx-{fid}", "kind": kind, "data": data}

    a.fx_natural = natural

    @app.route("/fx/natural", methods=["POST"])
    @a.login_required
    def fx_natural():
        """Страница сообщает: бросок с натуральной 20 или 1 записан. who — имя героя из окна броска, what — что бросали."""
        f = request.form
        n, who = f.get("n", type=int), clean(f.get("who"))
        if n not in (1, 20) or not who:
            return {"ok": False}, 400
        uid, admin = a.current_user()["id"], a.is_admin()
        mine = [ch for ch in a.load_characters("c.name = ? AND c.campaign_id IS NOT NULL", (who,)) if admin or ch["owner_id"] == uid]
        if not mine:                      # враг, НПС или чужой герой — без сцены
            return {"ok": False}
        live = [ch for ch in mine if a.running_session(ch["campaign_id"])]      # тёзки в разных кампаниях: берём ту, где идёт сессия
        ch = (live or mine)[0]
        fx = natural(ch["campaign_id"], n, ch["name"], f.get("what"))
        get_db().commit()
        return {"ok": True, "fx": fx}
