"""«Тихая сессия»: сайт молчит и не показывает сцены на весь экран — у всех и на телевизоре, пока Мастер не выключит.

Включает и выключает Мастер одним нажатием («Отряд», пульт телевизора, значок в шапке). Молчит всё, что сайт заводит сам:
звуки и заставки. Вместо заставки у каждого остаётся короткое сообщение (static/calm.js). То, что Мастер включает руками, —
музыка, вступление, материал, нулевая сессия, ритуал — играет как обычно. Личные настройки звука и движения не меняются:
тихая сессия только убавляет.

campaigns.calm_since — когда включили, пусто — выключена. Забытая тихая сессия кончается вместе с игровой: через две минуты
после «Завершить сессию» (заставка конца к этому времени уже показана сообщением). Прошлые сессии на неё не влияют.
"""
from datetime import datetime, timedelta

AFTER = 120          # секунд после конца сессии
ON = "Мастер включил тихую сессию: без звуков и сцен на весь экран"
OFF = "Мастер выключил тихую сессию"


def install(a):
    app, get_db = a.app, a.get_db

    def live(cids):
        """Кампании, где сейчас тихо: [{cid, live}]. live — идёт сессия (или только что кончилась): тогда тихо на любой
        странице сайта, иначе — только на страницах этой кампании."""
        cids = [int(c) for c in cids]
        if not cids:
            return []
        edge = (datetime.now() - timedelta(seconds=AFTER)).strftime("%Y-%m-%d %H:%M:%S")
        done = "SELECT 1 FROM sessions s WHERE s.campaign_id = c.id AND s.status = 'finished' AND s.finished_at >= c.calm_since AND s.finished_at"
        return [{"cid": r["id"], "live": bool(r["live"])} for r in get_db().execute(
            "SELECT c.id, EXISTS (SELECT 1 FROM sessions s WHERE s.campaign_id = c.id AND s.status = 'running')"
            f" OR EXISTS ({done} >= ?) AS live FROM campaigns c WHERE c.calm_since != '' AND c.id IN ({','.join('?' * len(cids))})"
            f" AND NOT EXISTS ({done} < ?) ORDER BY c.id", [edge, *cids, edge])]

    def is_on(cid):
        return bool(cid) and bool(live([cid]))

    def mine():
        """То же для открывающейся страницы: кампании того, кто смотрит (до первого опроса /live)."""
        user = a.current_user()
        if not user:
            return []
        if a.is_admin():
            rows = get_db().execute("SELECT id FROM campaigns WHERE calm_since != '' AND (sandbox_user IS NULL OR sandbox_user = ?)", (user["id"],))
        else:
            rows = get_db().execute("SELECT id FROM campaigns WHERE calm_since != '' AND (id IN (SELECT campaign_id FROM characters WHERE owner_id = ?)"
                                    " OR id IN (SELECT campaign_id FROM campaign_members WHERE user_id = ?))", (user["id"], user["id"]))
        return live([r["id"] for r in rows.fetchall()])

    @app.route("/campaign/<int:cid>/calm", methods=["POST"])
    @a.admin_required
    def calm_set(cid):
        a.get_campaign(cid)
        want = a.request.form.get("on") == "1"
        if want != is_on(cid):
            get_db().execute("UPDATE campaigns SET calm_since = ? WHERE id = ?", (a.now() if want else "", cid))
            a.log_event(cid, ON if want else OFF, kind="setting", gm_only=True)
            get_db().commit()
        if a.request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "on": want, "calm": mine()}
        return a.redirect(a.url_for("party", cid=cid))

    a.calm_live, a.calm_on = live, is_on
    app.jinja_env.globals.update(calm_on=is_on, calm_mine=mine)
