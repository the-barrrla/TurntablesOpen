"""Поле, фаза 3: ручной туман войны.

Туман — упорядоченный список операций «открыть / закрыть фигуру» (vtt_fog_ops): поле начинается закрытым, последняя операция,
накрывшая точку, решает. Черновик (draft = 1) видит только Мастер, пока не нажмёт «Открыть игрокам». Комнаты — заранее
обведённые области (vtt_shapes, layer = 'room'): касание открывает или закрывает целиком; их названия игрокам не уходят.
Фишки существ, местность и заявки под туманом игрокам и телевизору не отправляются (герои видны всегда).
Картинка поля до фазы 13 отдаётся целиком — сознательный компромисс ТЗ; миниатюру закрытого поля игрок не получает.

Подключается из turntables/vtt.py: install(a, K). Геометрия фигур — turntables/vtt_geom.py (in_shape, fog_closed).
"""
import json

from flask import g, request

from . import vtt_geom as G

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_fog_ops (      -- операции ручного тумана по порядку; draft = 1 — черновик Мастера
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    op         TEXT NOT NULL,                 -- show | hide
    shape      TEXT NOT NULL,                 -- JSON: rect | circle | poly | cells | all
    draft      INTEGER NOT NULL DEFAULT 1,
    user_id    INTEGER,
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_vtt_fog_ops ON vtt_fog_ops(map_id, id);
"""
MODES = {"none": "Без тумана", "manual": "Ручной", "vision": "По зрению", "both": "По зрению + ручной"}
MAX_OPS, MAX_ROOMS, MAX_POINTS, MAX_CELLS = 2000, 200, 200, 4000
FOG_COLS = ("id", "map_id", "op", "shape", "draft", "user_id", "created_at")


def clean_shape(raw, m, points=MAX_POINTS):
    """Проверяет фигуру из запроса и приводит числа; None — если это не фигура. Многоугольник длиннее points точек — тоже
    отказ: лишнее не отрезается, обрезанный контур замкнулся бы прямой через всё поле."""
    try:
        s = json.loads(raw) if isinstance(raw, str) else raw
        t = s.get("t")
        lim = 20 * max(m["w"], m["h"]) + 10000

        def num(v):
            v = float(v)
            if not (-lim <= v <= lim):
                raise ValueError
            return round(v, 2)
        if t == "all":
            return {"t": "all"}
        if t == "rect":
            x, y, w, h = num(s["x"]), num(s["y"]), num(s["w"]), num(s["h"])
            if w < 0:
                x, w = x + w, -w
            if h < 0:
                y, h = y + h, -h
            return {"t": "rect", "x": x, "y": y, "w": w, "h": h} if w >= 2 and h >= 2 else None
        if t == "circle":
            r = num(s["r"])
            return {"t": "circle", "x": num(s["x"]), "y": num(s["y"]), "r": r} if r >= 2 else None
        if t == "poly":
            p = [[num(q[0]), num(q[1])] for q in s["p"][:points + 1]]
            return {"t": "poly", "p": p} if 3 <= len(p) <= points else None
        if t == "cells":
            px, py = num(s["px"]), num(s["py"])
            cells = sorted({(int(q[0]), int(q[1])) for q in s["c"] if abs(int(q[0])) < 5000 and abs(int(q[1])) < 5000})[:MAX_CELLS]
            return {"t": "cells", "px": px, "py": py, "ox": num(s["ox"]), "oy": num(s["oy"]), "c": [list(c) for c in cells]} if cells and px >= 4 and py >= 4 else None
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return None
    return None


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    def mode_of(m):
        v = jload(m["settings"]).get("fog")
        return v if v in MODES else "none"

    K.fog_mode = mode_of

    def ops_of(mid, published):
        """Операции тумана по порядку; published — только отправленные игрокам. Разбираются один раз на запрос."""
        cache = g.setdefault("_vtt_fog", {})
        key = (mid, bool(published))
        if key not in cache:
            rows = get_db().execute("SELECT id, op, shape, draft FROM vtt_fog_ops WHERE map_id = ?" + (" AND draft = 0" if published else "") + " ORDER BY id", (mid,)).fetchall()
            cache[key] = [{"id": r["id"], "op": r["op"], "s": jload(r["shape"]), "draft": bool(r["draft"])} for r in rows]
        return cache[key]

    def forget(mid):
        cache = g.get("_vtt_fog")
        if cache:
            cache.pop((mid, True), None)
            cache.pop((mid, False), None)

    def closed_at(m, x, y):
        """Закрыта ли точка туманом для игроков и ТВ (по отправленным операциям)."""
        return mode_of(m) != "none" and G.fog_closed(ops_of(m["id"], True), x, y)

    K.fog_closed_at = closed_at

    def token_hidden(t, m):
        """Скрывает ли туман фишку от игроков: существо видно, если открыт его центр или хотя бы один из углов пространства.
        Герои и их спутники видны всегда — отряд знает, где он сам."""
        if mode_of(m) == "none" or t["actor"].startswith("pc:") or jload(t["data"]).get("pal"):
            return False
        ops = ops_of(m["id"], True)
        half = G.SIZES.get(t["size"], 1) * (m["grid_px"] or 70.0) * .4
        pts = [(t["x"], t["y"])] + [(t["x"] + dx * half, t["y"] + dy * half) for dx in (-1, 1) for dy in (-1, 1)]
        return all(G.fog_closed(ops, px, py) for px, py in pts)

    K.fog_hides = token_hidden

    # ---------------- ревизии тумана: общая (с черновиком) и «для игроков» ----------------
    def bump(m, published):
        st = jload(get_db().execute("SELECT settings FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()[0])
        st["fog_seq"] = st.get("fog_seq", 0) + 1
        if published:
            st["fog_pub"] = st.get("fog_pub", 0) + 1
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), m["id"]))
        forget(m["id"])

    K.fog_bump = bump

    def stamp(m, role):
        st = jload(m["settings"])
        return f"{mode_of(m)}:{st.get('fog_seq', 0) if role == 'gm' else st.get('fog_pub', 0)}"

    K.fog_stamp = stamp

    def rooms(mid):
        return get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room' ORDER BY id", (mid,)).fetchall()

    def view(m, role):
        """Туман для зрителя: Мастеру — все операции, черновик, комнаты с названиями; игроку и ТВ — только отправленное."""
        st = jload(m["settings"])
        gm = role == "gm"
        ops = ops_of(m["id"], not gm)
        d = {"mode": mode_of(m), "ops": [{"op": o["op"], "s": o["s"], **({"draft": True} if gm and o["draft"] else {})} for o in ops]}
        if gm:
            d.update(instant=bool(st.get("fog_instant")), auto=bool(st.get("fog_rooms")), drafts=sum(1 for o in ops if o["draft"]),
                     rooms=[{"id": r["id"], "name": jload(r["props"]).get("name", ""), "s": jload(r["geom"])} for r in rooms(m["id"])])
        return d

    K.fog_view = view

    # ---------------- запись ----------------
    def fog_rows(mid, where="", args=()):
        return {f"f{r['id']}": dict(r) for r in get_db().execute("SELECT * FROM vtt_fog_ops WHERE map_id = ?" + where, (mid, *args))}

    def add_op(m, op, shape, draft):
        """Добавляет операцию; «открыть всё / закрыть всё» заменяет собой всё, что было раньше (в том же виде — черновик или нет)."""
        db, mid, before = get_db(), m["id"], {}
        if shape.get("t") == "all" and not draft:
            before = fog_rows(mid)
            db.execute("DELETE FROM vtt_fog_ops WHERE map_id = ?", (mid,))
        fid = db.execute("INSERT INTO vtt_fog_ops (map_id, op, shape, draft, user_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (mid, op, json.dumps(shape, ensure_ascii=False), 1 if draft else 0, a.current_user()["id"], now())).lastrowid
        after = fog_rows(mid, " AND id = ?", (fid,))
        for k in before:
            after.setdefault(k, None)
        return {k: before.get(k) for k in after}, after

    WORDS = {"show": "открыто", "hide": "закрыто"}

    # ---------------- «Вошли в комнату — она открылась» ----------------
    def walkers(m):
        """Где на поле стоят герои и их спутники."""
        rows = get_db().execute("SELECT x, y FROM vtt_tokens WHERE map_id = ? AND hidden = 0 AND (actor LIKE 'pc:%' OR json_extract(data, '$.pal') IS NOT NULL)", (m["id"],))
        return [(r["x"], r["y"]) for r in rows]

    def room_enter(m, pts):
        """Комнаты, в которых есть хоть одна из этих точек, открываются целиком и сразу у игроков. Каждая сама — один раз: закрытую рукой
        Мастера не открываем, пока герои из неё не вышли. Возвращает названия открытых."""
        st = jload(m["settings"])
        if not pts or not st.get("fog_rooms") or mode_of(m) not in ("manual", "both"):
            return []
        got = []
        for r in rooms(m["id"]):
            p = jload(r["props"])
            if p.get("seen"):
                continue
            s = jload(r["geom"])
            if any(G.in_shape(s, x, y) for x, y in pts):
                add_op(m, "show", s, draft=False)
                room_seen(r, 1)
                got.append(p.get("name") or "комната")
        if got:
            bump(m, True)
            K.write_op(m, "note", [], label="Герои вошли: " + ", ".join(f"«{n}»" for n in got[:4]) + (f" и ещё {len(got) - 4}" if len(got) > 4 else ""))
            a.bump(m["campaign_id"])
        return got

    def room_seen(r, on):
        """Помнит, что комната уже открывалась. Возвращает (строка до, строка после) — для отмены."""
        p = jload(r["props"])
        p.pop("seen", None)
        if on:
            p["seen"] = 1
        get_db().execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"]))
        return dict(r), dict(get_db().execute("SELECT * FROM vtt_shapes WHERE id = ?", (r["id"],)).fetchone())

    def room_closed(m, rs):
        """Мастер закрыл комнаты: герои ещё внутри — ждём, пока выйдут, иначе откроется, когда войдут снова."""
        pts, before, after = walkers(m), {}, {}
        for r in rs:
            s = jload(r["geom"])
            before[f"s{r['id']}"], after[f"s{r['id']}"] = room_seen(r, any(G.in_shape(s, x, y) for x, y in pts))
        return before, after

    def room_scan(m, c=None):
        """При запросе состояния поля: герой стоит в закрытой комнате — она открывается. Возвращает свежую строку поля."""
        if not jload(m["settings"]).get("fog_rooms") or not room_enter(m, walkers(m)):
            return m
        get_db().commit()
        return get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.room_enter, K.room_scan = room_enter, room_scan
    K.leads = lambda t: not t["hidden"] and (t["actor"].startswith("pc:") or bool(jload(t["data"]).get("pal")))

    @app.route("/map/<int:mid>/fog", methods=["POST"])
    @a.admin_required
    def vtt_fog(mid):
        m, c = K.gm_field(mid)
        db, f = get_db(), request.form
        act, st = f.get("action", ""), jload(m["settings"])
        since = f.get("since", type=int)
        instant = bool(st.get("fog_instant"))
        published = False
        if act == "mode":
            if f.get("mode") not in MODES:
                return K.fail("Неизвестный вид тумана.")
            st["fog"] = f.get("mode")
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
            K.write_op(m, "field", [], label="Туман: " + MODES[st["fog"]].lower())
            bump(m, True)
            a.bump(m["campaign_id"])
            return K.done(m, c, since)
        if act == "instant":
            st["fog_instant"] = 1 if f.get("on") == "1" else 0
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
            K.write_op(m, "field", [], label="")
            bump(m, False)
            return K.done(m, c, since)
        if act == "auto":
            st["fog_rooms"] = 1 if f.get("on") == "1" else 0
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
            K.write_op(m, "field", [], label="Туман: комната " + ("открывается, когда герой вошёл" if st["fog_rooms"] else "открывается только рукой"))
            bump(m, False)
            return K.done(m, c, since)
        if mode_of(m) == "none":
            return K.fail("На этом поле туман выключен. Включите «Ручной» в инструменте «Туман».", 409, "off")
        if mode_of(m) == "vision" and act not in ("room_add", "room_del"):
            return K.fail("Туман «По зрению» открывается сам. Чтобы открывать ещё и вручную, включите «По зрению + ручной».", 409, "vision")
        if act in ("op", "all", "none"):
            op = "show" if act == "all" else "hide" if act == "none" else f.get("op")
            shape = {"t": "all"} if act in ("all", "none") else clean_shape(f.get("shape"), m)
            if op not in WORDS or shape is None:
                return K.fail("Не получилось прочитать фигуру тумана.")
            if db.execute("SELECT COUNT(*) FROM vtt_fog_ops WHERE map_id = ?", (mid,)).fetchone()[0] >= MAX_OPS:
                return K.fail("В тумане слишком много мазков. Нажмите «Открыть всё» или «Закрыть всё», чтобы начать заново.", 409, "many")
            before, after = add_op(m, op, shape, draft=not instant)
            published = instant
            if act == "none":
                b2, a2 = room_closed(m, rooms(mid))
                before.update(b2)
                after.update(a2)
            label = ("Туман: всё " if shape["t"] == "all" else "Туман: ") + WORDS[op] + ("" if instant else " (черновик)")
            K.write_op(m, "edit", [], before, after, label)
        elif act == "room":
            r = db.execute("SELECT * FROM vtt_shapes WHERE id = ? AND map_id = ? AND layer = 'room'", (f.get("id", type=int), mid)).fetchone()
            if r is None:
                return K.fail("Комната не найдена.", 409, "gone")
            shape = jload(r["geom"])
            cx, cy = G.shape_center(shape)
            op = "show" if G.fog_closed(ops_of(mid, False), cx, cy) else "hide"          # по текущему виду у Мастера (с черновиком)
            before, after = add_op(m, op, shape, draft=not instant)
            published = instant
            if op == "hide":
                b2, a2 = room_closed(m, [r])
            else:
                b2, a2 = ({f"s{r['id']}": x} for x in room_seen(r, 1))
            before.update(b2)
            after.update(a2)
            name = jload(r["props"]).get("name") or "комната"
            K.write_op(m, "edit", [], before, after, f"Туман: «{name}» — {WORDS[op]}" + ("" if instant else " (черновик)"))
        elif act == "room_add":
            shape = clean_shape(f.get("shape"), m)
            if shape is None or shape["t"] == "all":
                return K.fail("Обведите комнату прямоугольником или многоугольником.")
            if len(rooms(mid)) >= MAX_ROOMS:
                return K.fail("Слишком много комнат на одном поле.", 409, "many")
            name = " ".join((f.get("name") or "").split())[:60] or f"Комната {len(rooms(mid)) + 1}"
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, 'room', ?, ?, ?, 'gm', ?, ?)",
                             (mid, shape["t"], json.dumps(shape), json.dumps({"v": 1, "name": name}, ensure_ascii=False), now(), now())).lastrowid
            K.write_op(m, "edit", [], {f"s{sid}": None}, {f"s{sid}": dict(db.execute("SELECT * FROM vtt_shapes WHERE id = ?", (sid,)).fetchone())}, f"Комната «{name}» обведена")
        elif act == "room_del":
            r = db.execute("SELECT * FROM vtt_shapes WHERE id = ? AND map_id = ? AND layer = 'room'", (f.get("id", type=int), mid)).fetchone()
            if r is None:
                return K.fail("Комната не найдена.", 409, "gone")
            db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
            K.write_op(m, "edit", [], {f"s{r['id']}": dict(r)}, {f"s{r['id']}": None}, f"Комната «{jload(r['props']).get('name', '')}» убрана")
        elif act == "send":             # «Открыть игрокам»: черновик становится настоящим туманом
            before = fog_rows(mid, " AND draft = 1")
            if not before:
                return K.fail("В черновике тумана нет изменений.", 409, "empty")
            db.execute("UPDATE vtt_fog_ops SET draft = 0 WHERE map_id = ? AND draft = 1", (mid,))
            after = fog_rows(mid, f" AND id IN ({','.join('?' * len(before))})", [int(k[1:]) for k in before])
            K.write_op(m, "edit", [], before, after, f"Туман открыт игрокам, изменений: {len(before)}")
            published = True
        elif act == "discard":
            before = fog_rows(mid, " AND draft = 1")
            if not before:
                return K.fail("В черновике тумана нет изменений.", 409, "empty")
            db.execute("DELETE FROM vtt_fog_ops WHERE map_id = ? AND draft = 1", (mid,))
            K.write_op(m, "edit", [], before, {k: None for k in before}, f"Черновик тумана отменён, изменений: {len(before)}")
        else:
            return K.fail("Неизвестное действие.")
        bump(m, published)
        if published:
            a.bump(m["campaign_id"])          # под туманом могли быть участники боя: порядок ходов у игроков меняется
        return K.done(m, c, since)

    def restore(m, key, row):
        """Отмена и повтор поля: вернуть или убрать операцию тумана (ключ «f<номер>»)."""
        db = get_db()
        if row is None:
            db.execute("DELETE FROM vtt_fog_ops WHERE id = ? AND map_id = ?", (int(key[1:]), m["id"]))
        else:
            db.execute(f"INSERT OR REPLACE INTO vtt_fog_ops ({', '.join(FOG_COLS)}) VALUES ({', '.join('?' * len(FOG_COLS))})", [row.get(k) for k in FOG_COLS])

    K.fog_restore = restore
