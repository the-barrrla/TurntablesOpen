"""Поле, фаза 6б: рисунки, надписи и метки на поле.

Рисунок (перо, стрелка, круг, надпись) — фигура в vtt_shapes, слой draw: кому виден (всем, только мне, только Мастеру)
и срок («на минуту» — быстро показать тактику — или насовсем). Игроки рисуют, только если Мастер включил это в настройках
кампании. Метка (слой pin) — значок с названием и заметкой, со ссылкой на статью вики или на материал; у Мастера —
«скрыто от игроков», у игрока — «всем» или «только мне»; Мастер видит и убирает любые. Рисунки «только мне» и
«только Мастеру» и скрытые метки игрокам и телевизору не отправляются; секретная статья игроку не раскрывается.

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import math
import time

from flask import abort, g, request, url_for

INKS = ("gold", "red", "blue", "white")
WIDTHS = (2, 4, 8)
ICONS = {"place": "u-pin", "star": "u-flag", "danger": "u-skull", "question": "u-question", "loot": "u-chest", "note": "u-quill", "door": "u-door", "camp": "u-home"}
MAX_DRAW, MAX_PINS, MAX_PTS, TTL = 300, 120, 400, 60


def clean_draw(f, m):
    """Рисунок из формы → (вид, геометрия) или None. Координаты — пиксели картинки поля."""
    lim = (-200, m["w"] + 200, -200, m["h"] + 200)

    def pt(p):
        x, y = float(p[0]), float(p[1])
        if not (math.isfinite(x) and math.isfinite(y)) or not (lim[0] <= x <= lim[1] and lim[2] <= y <= lim[3]):
            raise ValueError
        return [round(x, 1), round(y, 1)]
    try:
        t, raw = f.get("t"), json.loads(f.get("g") or "{}")
        if t == "path":
            p = [pt(q) for q in raw["p"][:MAX_PTS]]
            return (t, {"p": p}) if len(p) >= 2 else None
        if t == "arrow":
            a_, b_ = pt(raw["a"]), pt(raw["b"])
            return (t, {"a": a_, "b": b_}) if math.hypot(b_[0] - a_[0], b_[1] - a_[1]) >= 6 else None
        if t == "circle":
            c = pt([raw["x"], raw["y"]])
            r = float(raw["r"])
            return (t, {"x": c[0], "y": c[1], "r": round(r, 1)}) if 4 <= r <= 5000 else None
        if t == "text":
            c = pt([raw["x"], raw["y"]])
            return (t, {"x": c[0], "y": c[1]})
    except (ValueError, TypeError, KeyError, IndexError):
        return None
    return None


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    def rows(mid, layer):
        cache = g.setdefault("_vtt_draw", {})
        if (mid, layer) not in cache:
            cache[(mid, layer)] = [dict(r) for r in get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = ? ORDER BY id", (mid, layer))]
        return cache[(mid, layer)]

    def forget(mid):
        for k in [k for k in (g.get("_vtt_draw") or {}) if k[0] == mid]:
            g._vtt_draw.pop(k, None)

    def may_draw(c):
        return bool(K.vtt_rules(c).get("draw_players"))

    def sees(r, role, uid):
        """Кому видна фигура: all — всем; gm — Мастеру; self — автору (и Мастеру)."""
        if role == "gm":
            return True
        return r["vis"] == "all" or (r["vis"] == "self" and role == "pl" and r["owner_id"] == uid)

    def view(out, m, c, role, uid):
        t, draws = time.time(), []
        for r in rows(m["id"], "draw"):
            p = jload(r["props"])
            if not sees(r, role, uid) or (p.get("exp") and p["exp"] <= t):
                continue
            d = {"id": r["id"], "t": r["shape"], "g": jload(r["geom"]), "color": p.get("color", "gold"), "w": p.get("w", 4)}
            if p.get("text"):
                d["text"] = p["text"]
                font = p.get("f") and a.map_font(p["f"])        # свой шрифт могли удалить: тогда обычный
                if font:
                    d["font"] = font
            if p.get("exp"):
                d["left"] = round(p["exp"] - t, 1)
            if r["owner_id"] == uid and role != "tv":
                d["mine"] = True
            if role == "gm" or d.get("mine"):
                d["vis"] = r["vis"]
            if role == "gm":
                d["who"] = p.get("who", "")
            draws.append(d)
        pins, admin = [], role == "gm"
        for r in rows(m["id"], "pin"):
            if not sees(r, role, uid):
                continue
            p, gm_ = jload(r["props"]), jload(r["geom"])
            mine = r["owner_id"] == uid and role != "tv"
            if role != "gm" and not mine and K.fog_closed_at(m, gm_["x"], gm_["y"]):
                continue                      # метка Мастера под туманом игрокам не уходит
            d = {"id": r["id"], "x": gm_["x"], "y": gm_["y"], "title": p.get("title", ""), "note": p.get("note", ""), "icon": ICONS.get(p.get("icon"), "u-pin"), "ik": p.get("icon", "place"),
                 "who": p.get("who", "")}
            art = a.get_article(p["article"]) if p.get("article") else None
            if art is not None and art["is_secret"] and not admin:
                art = None                    # секретная статья игроку не раскрывается — как у мест на карте мира
            if art is not None:
                d.update(href=url_for("article", title=art["title"]), excerpt=a.plain_excerpt(art["content"], 220), article=art["title"])
            if mine:
                d["mine"] = True
            if admin or mine:
                d["vis"] = r["vis"]
            if admin and p.get("handout"):
                h = get_db().execute("SELECT id, title FROM handouts WHERE id = ? AND campaign_id = ?", (p["handout"], m["campaign_id"])).fetchone()
                if h:
                    d["handout"] = {"id": h["id"], "title": h["title"], "url": url_for("party", cid=m["campaign_id"]) + "#handouts"}
            pins.append(d)
        out["draws"], out["pins"] = draws, pins
        if admin:
            out["mats"] = [{"id": h["id"], "title": h["title"]} for h in get_db().execute("SELECT id, title FROM handouts WHERE campaign_id = ? ORDER BY id DESC LIMIT 60", (m["campaign_id"],))]

    base_extras = K.play_extras

    def extras(out, m, c, role, uid, args, full):
        base_extras(out, m, c, role, uid, args, full)
        view(out, m, c, role, uid)

    K.play_extras = extras
    base_rules = K.play_rules

    def rules_view(c, m):
        d = base_rules(c, m)
        d["draw"] = may_draw(c)
        return d

    K.play_rules = rules_view

    def skey(sid):
        r = get_db().execute("SELECT * FROM vtt_shapes WHERE id = ?", (sid,)).fetchone()
        return {f"s{sid}": dict(r) if r else None}

    def who_of(c, u, role):
        if role == "gm":
            return "Мастер"
        r = get_db().execute("SELECT name FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' AND veiled = 0 AND joined = 1 ORDER BY id", (c["id"], u["id"])).fetchone()
        return r["name"] if r else u["username"]

    def pin_props(f, c, role, old=None):
        p = dict(old or {"v": 1})
        if f.get("title") is not None:
            p["title"] = " ".join(f.get("title").split())[:75]
        if f.get("note") is not None:
            p["note"] = f.get("note").strip()[:500]
        if f.get("icon") in ICONS:
            p["icon"] = f.get("icon")
        if f.get("article") is not None:
            title = " ".join(f.get("article").split())
            if title:
                art = a.get_article(title)
                if art is None or (art["is_secret"] and role != "gm"):
                    return None, "Статьи с таким названием в вики нет."
                p["article"] = art["title"]
            else:
                p.pop("article", None)
        if role == "gm" and f.get("handout") is not None:
            h = get_db().execute("SELECT id FROM handouts WHERE id = ? AND campaign_id = ?", (f.get("handout", type=int) or 0, c["id"])).fetchone()
            p["handout"] = h["id"] if h else 0
        if not p.get("title"):
            return None, "У метки должно быть название."
        return p, None

    @app.route("/map/<int:mid>/draw", methods=["POST"])
    @a.login_required
    def vtt_draw(mid):
        m, c, role = K.get_field(mid)
        db, f, u = get_db(), request.form, a.current_user()
        act, since = f.get("action", ""), f.get("since", type=int)
        if role == "tv":
            abort(403)
        gm = role == "gm"
        if not gm and not a.players_can_act(c):
            return K.fail("Сессия не идёт или Мастер не включил «Игроки сами вносят данные».", 403, "frozen")
        if act == "add":
            if not gm and not may_draw(c):
                return K.fail("Рисовать на поле может только Мастер (он может разрешить это в настройках кампании).", 403, "gm_only")
            got = clean_draw(f, m)
            if got is None:
                return K.fail("Не получилось прочитать рисунок.")
            t, geom = got
            text = " ".join((f.get("text") or "").split())[:100]
            if t == "text" and not text:
                return K.fail("Напишите текст надписи.")
            old = [r["id"] for r in rows(mid, "draw") if 0 < (jload(r["props"]).get("exp") or 0) < time.time()]
            if old:                           # отжившие «на минуту» рисунки убираем заодно
                db.execute(f"DELETE FROM vtt_shapes WHERE id IN ({','.join('?' * len(old))})", old)
            forget(mid)
            if len(rows(mid, "draw")) >= MAX_DRAW:
                return K.fail("На поле слишком много рисунков, уберите лишние.", 409, "many")
            vis = f.get("vis") if f.get("vis") in ("all", "self", "gm") else "all"
            if gm and vis == "self":
                vis = "gm"
            if not gm and vis == "gm":
                vis = "self"
            w = f.get("w", type=int)
            props = {"v": 1, "color": f.get("color") if f.get("color") in INKS else "gold", "w": w if w in WIDTHS else 4, "who": who_of(c, u, role),
                     "exp": round(time.time() + TTL, 1) if f.get("ttl") == "60" else 0}
            if text:
                props["text"] = text
                if gm and f.get("font") and a.map_font(f["font"]):
                    props["f"] = f["font"]
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, owner_id, created_at, updated_at) VALUES (?, 'draw', ?, ?, ?, ?, ?, ?, ?)",
                             (mid, t, json.dumps(geom), json.dumps(props, ensure_ascii=False), vis, u["id"], now(), now())).lastrowid
            forget(mid)
            K.write_op(m, "edit", [], {f"s{sid}": None}, skey(sid), "Рисунок" + ("" if gm else f" — {props['who']}") + (": надпись «" + text + "»" if t == "text" else ""))
            return K.done(m, c, since, id=sid)
        if act == "clear":
            mine = " AND owner_id = ?" if (not gm or f.get("scope") != "all") else ""
            args = (mid,) + ((u["id"],) if mine else ())
            before = {f"s{r['id']}": dict(r) for r in db.execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'draw'" + mine, args)}
            if not before:
                return K.fail("Рисунков нет.", 409, "empty")
            db.execute("DELETE FROM vtt_shapes WHERE map_id = ? AND layer = 'draw'" + mine, args)
            forget(mid)
            K.write_op(m, "edit", [], before, {k: None for k in before}, f"Рисунки убраны: {len(before)}")
            return K.done(m, c, since)
        if act == "pin_add":
            x, y = f.get("x", type=float), f.get("y", type=float)
            if x is None or y is None or not (0 <= x <= m["w"] and 0 <= y <= m["h"]):
                return K.fail("Метку ставят на самом поле.")
            if len(rows(mid, "pin")) >= MAX_PINS:
                return K.fail("На поле слишком много меток.", 409, "many")
            props, err = pin_props(f, c, role)
            if err:
                return K.fail(err)
            props["who"] = who_of(c, u, role)
            vis = (f.get("vis") if f.get("vis") in ("all", "gm") else "all") if gm else ("self" if f.get("vis") == "self" else "all")
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, owner_id, created_at, updated_at) VALUES (?, 'pin', 'point', ?, ?, ?, ?, ?, ?)",
                             (mid, json.dumps({"x": round(x, 1), "y": round(y, 1)}), json.dumps(props, ensure_ascii=False), vis, u["id"], now(), now())).lastrowid
            forget(mid)
            K.write_op(m, "edit", [], {f"s{sid}": None}, skey(sid), f"Метка «{props['title']}»" + ("" if gm else f" — {props['who']}"))
            return K.done(m, c, since, id=sid)
        r = db.execute("SELECT * FROM vtt_shapes WHERE id = ? AND map_id = ? AND layer IN ('draw', 'pin')", (f.get("id", type=int), mid)).fetchone()
        if r is None or not sees(r, role, u["id"]):
            return K.fail("Не найдено. Возможно, уже убрано.", 409, "gone")
        if not gm and r["owner_id"] != u["id"]:
            abort(403)
        before = {f"s{r['id']}": dict(r)}
        if act == "del":
            db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
            forget(mid)
            K.write_op(m, "edit", [], before, {f"s{r['id']}": None}, "Рисунок убран" if r["layer"] == "draw" else f"Метка «{jload(r['props']).get('title', '')}» убрана")
            return K.done(m, c, since)
        if act == "pin_edit" and r["layer"] == "pin":
            props, err = pin_props(f, c, role, jload(r["props"]))
            if err:
                return K.fail(err)
            sets, args = ["props = ?", "updated_at = ?"], [json.dumps(props, ensure_ascii=False), now()]
            vis = f.get("vis")
            if vis and ((gm and vis in ("all", "gm") and r["vis"] != "self") or (not gm and vis in ("all", "self"))):
                sets.append("vis = ?")
                args.append(vis)
            x, y = f.get("x", type=float), f.get("y", type=float)
            if x is not None and y is not None and 0 <= x <= m["w"] and 0 <= y <= m["h"]:
                sets.append("geom = ?")
                args.append(json.dumps({"x": round(x, 1), "y": round(y, 1)}))
            db.execute(f"UPDATE vtt_shapes SET {', '.join(sets)} WHERE id = ?", (*args, r["id"]))
            forget(mid)
            K.write_op(m, "edit", [], before, skey(r["id"]), f"Метка «{props['title']}» изменена")
            return K.done(m, c, since)
        return K.fail("Неизвестное действие.")
