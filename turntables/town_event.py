"""Беда и праздник: пожар, осада, наводнение, ярмарка. Сам город не меняется — в settings["ev"] карты лежит, что случилось:
{k — вид, v — сила 1…3, d — район с единицы или 0 (весь город), s — случайное число, where — название района, hit — какие дома сгорели,
горят, в воде, tell — игрокам сообщили}. Картину рисует браузер Мастера (static/townmap/trouble.js), варианты картинки для дня, вечера и
ночи хранит town_look под ключами «day+ev», «dusk+ev», «night+ev». Убрали событие — карта прежняя.

Подключение: install(a) после town_focus.install.
"""
import json
import os

from flask import abort, request, url_for

KINDS = {
    "fire": ("Пожар", "u-flame", "🔥 Пожар", "Пожар потушен"),
    "siege": ("Осада", "u-tower", "⚔ Осада", "Осада снята"),
    "flood": ("Наводнение", "u-water", "🌊 Наводнение", "Вода ушла"),
    "fair": ("Ярмарка", "u-celebrate", "🎪 Ярмарка", "Ярмарка закончилась"),
}
DOORS = {"burnt": "Сгорел", "fire": "Горит", "wet": "Затоплено"}


def door(ev, spot, house):
    """Что беда или праздник делает с домом: {on, text} вместо часов работы; не задело — None."""
    for k, text in DOORS.items():
        if spot in ev["hit"].get(k, ()):
            return {"on": 0, "text": text}
    return {"on": 1, "text": "Открыто всю ночь"} if ev["k"] == "fair" and house in ("tavern", "inn") else None


def core(ev):
    """То, от чего зависит картинка."""
    return [ev["k"], ev["v"], ev["d"], ev["s"]]


def install(a):
    app, get_db = a.app, a.get_db
    was_payload, was_copy = a.world_payload, a.map_copy

    def keep(mid, ev):
        """Начать, поменять или убрать событие: прежние картинки с ним больше не нужны."""
        db = get_db()
        st = json.loads(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] or "{}")
        st.pop("ev", None)
        if ev is not None:
            st["ev"] = ev
        db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        for r in db.execute("SELECT file FROM map_town_pics WHERE map_id = ? AND k LIKE '%+ev'", (mid,)).fetchall():
            try:
                os.remove(os.path.join(a.MAP_DIR, r["file"]))
            except OSError:
                pass
        db.execute("DELETE FROM map_town_pics WHERE map_id = ? AND k LIKE '%+ev'", (mid,))

    def on_payload(m, data):
        data = was_payload(m, data)
        if a.town_row(m["id"]) is None:
            return data
        ev = json.loads(m["settings"] or "{}").get("ev")
        if ev:
            data["ev"] = {"k": ev["k"], "t": KINDS[ev["k"]][0], "ic": KINDS[ev["k"]][1], "where": ev["where"]}
        if a.is_admin():
            data["town"]["event"] = url_for("town_event", mid=m["id"])
            if ev:
                data["town"]["ev"] = {k: ev[k] for k in ("k", "v", "d", "s", "where")}
        return data

    def copy_map(m, cid, title, **rel):
        new = was_copy(m, cid, title, **rel)
        if a.town_row(new) is not None:
            keep(new, None)
        return new

    a.world_payload, a.map_copy = on_payload, copy_map

    @app.route("/map/<int:mid>/event", methods=["POST"])
    @a.admin_required
    def town_event(mid):
        """start — началось или поменялось, stop — вернуть прежний вид."""
        m, f = a.get_map(mid), request.form
        if a.town_row(mid) is None:
            abort(404)
        was, tell = json.loads(m["settings"] or "{}").get("ev"), f.get("tell") == "1"
        if f.get("act") == "stop":
            if was:
                keep(mid, None)
                if was.get("tell"):
                    a.log_event(m["campaign_id"], f"{KINDS[was['k']][3]}: {was['where'] or a.map_name(m)}", kind="note")
        elif f.get("act") == "start" and f.get("k") in KINDS:
            v, d, s = (f.get(k, type=int) for k in ("v", "d", "s"))
            try:
                hit = {k: [int(n) for n in L][:6000] for k, L in json.loads(f.get("hit") or "{}").items() if k in DOORS}
            except (TypeError, ValueError, AttributeError):
                hit = None
            if v not in (1, 2, 3) or d is None or not 0 <= d < 500 or s is None or hit is None:
                return {"ok": False, "error": "Событие не дошло. Попробуйте ещё раз."}, 400
            where = " ".join((f.get("where") or "").split())[:60] if d else ""
            keep(mid, {"k": f["k"], "v": v, "d": d, "s": s % 100000, "where": where, "hit": hit, "tell": int(tell or bool(was and was["k"] == f["k"] and was.get("tell")))})
            if tell:
                text = f"{KINDS[f['k']][2]}: {where or a.map_name(m)}"
                a.log_event(m["campaign_id"], text, kind="note")
                a.notify_campaign(m["campaign_id"], text, url_for("campaign_map", cid=m["campaign_id"], m=mid))
        else:
            abort(400)
        a.bump(m["campaign_id"])
        get_db().commit()
        return {"ok": True, "data": a.map_payload(a.get_map(mid))}
