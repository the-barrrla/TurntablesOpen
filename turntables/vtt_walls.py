"""Поле, фаза 4: стены, двери и Universal VTT.

Преграда — отрезок в пикселях картинки с видом (стена, дверь, тайная дверь, окно, решётка, невидимая стена, завеса, низкая
преграда) и четырьмя галочками: не пройти, не видно, не светит, область не проходит. Сейчас работает «не пройти» (движение
фишек, vtt_play.py); зрение, свет и области возьмут остальные галочки в своих фазах. Стены игрокам и телевизору не уходят
вообще — только обычные двери, которые не закрыты туманом (чтобы их можно было открыть). Тайная дверь для игрока — стена.

Подключается из turntables/vtt.py: install(a, K).
"""
import base64
import binascii
import json
import math
import os
import time
from urllib.parse import quote

from flask import Response, abort, g, request

from . import vtt_geom as G

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_walls (        -- преграды поля: стены, двери, окна
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id   INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    x1       REAL NOT NULL,
    y1       REAL NOT NULL,
    x2       REAL NOT NULL,
    y2       REAL NOT NULL,
    kind     TEXT NOT NULL DEFAULT 'wall',    -- wall | door | secret | window | grate | invisible | curtain | low
    flags    INTEGER NOT NULL DEFAULT 15,     -- биты: 1 не пройти, 2 не видно, 4 не светит, 8 область не проходит
    cover    TEXT NOT NULL DEFAULT '',
    door     TEXT NOT NULL DEFAULT '',        -- у дверей: open | closed | locked
    dc_pick  INTEGER,
    dc_break INTEGER,
    side     INTEGER NOT NULL DEFAULT 0,
    obj_id   INTEGER,
    src      TEXT NOT NULL DEFAULT '',        -- '' | uvtt | uvtt-obj | room | auto (по картинке)
    rev      INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_vtt_walls_map ON vtt_walls(map_id);
"""

MOVE, SIGHT, LIGHT, AOE = 1, 2, 4, 8
KINDS = {"wall": ("Стена", 15), "door": ("Дверь", 15), "secret": ("Тайная дверь", 15), "window": ("Окно", MOVE | AOE),
         "grate": ("Решётка, бойница", MOVE), "invisible": ("Невидимая стена", MOVE | AOE), "curtain": ("Завеса", SIGHT | LIGHT),
         "low": ("Низкая преграда", 0)}
DOORS = ("door", "secret")
STATES = {"open": "открыта", "closed": "закрыта", "locked": "заперта", "broken": "сломана"}
WALL_COLS = ("id", "map_id", "x1", "y1", "x2", "y2", "kind", "flags", "cover", "door", "dc_pick", "dc_break", "side", "obj_id", "src", "rev",
             "dc_find", "hp", "hp_max", "ac", "tough")          # tough — прочность (turntables/breakables.py)
MAX_WALLS, MAX_ADD, MAX_UVTT = 6000, 800, 80 * 1024 * 1024
WALL_BUDGET = 2000         # столько преград поле держит без оговорок: больше — предупреждение Мастеру
UVTT_EXT = ("dd2vtt", "uvtt", "df2vtt")


def blocks(w):
    """Мешает ли преграда пройти прямо сейчас (открытая дверь не мешает)."""
    return bool(w["flags"] & MOVE) and not (w["kind"] in DOORS and w["door"] in ("open", "broken"))


def image_ext(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return ""


def parse_uvtt(raw):
    """Разбирает файл Universal VTT. Возвращает (данные, None) или (None, текст ошибки). Координаты — в клетках, как в файле."""
    try:
        d = json.loads(raw.decode("utf-8-sig"))
        res = d["resolution"]
        ppg = float(res["pixels_per_grid"])
        origin = res.get("map_origin") or {}
        size = res.get("map_size") or {}
        ox, oy = float(origin.get("x", 0)), float(origin.get("y", 0))
        cols, rows = float(size.get("x", 0)), float(size.get("y", 0))
    except (ValueError, TypeError, KeyError, AttributeError, UnicodeDecodeError):
        return None, "Это не файл Universal VTT."
    if not (4 <= ppg <= 2000):
        return None, "Это не файл Universal VTT."
    if not d.get("image"):
        return None, "В файле нет картинки."
    try:
        img = base64.b64decode(d["image"], validate=False)
    except (binascii.Error, ValueError, TypeError):
        return None, "Картинка в файле повреждена."
    if not image_ext(img):
        return None, "Картинка в файле повреждена."

    def pt(p):
        x, y = float(p["x"]), float(p["y"])
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError
        return (x - ox, y - oy)

    def lines(key):
        out = []
        for line in d.get(key) or []:
            try:
                pts = [pt(p) for p in line]
            except (ValueError, TypeError, KeyError):
                continue
            out.extend((a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:]) if a != b)
        return out

    doors = []
    for p in d.get("portals") or []:
        try:
            a, b = pt(p["bounds"][0]), pt(p["bounds"][1])
        except (ValueError, TypeError, KeyError, IndexError):
            continue
        if a != b:
            doors.append((a[0], a[1], b[0], b[1], bool(p.get("closed", True))))
    lights = []
    for p in d.get("lights") or []:
        try:
            x, y = pt(p["position"])
            lights.append({"x": x, "y": y, "range": float(p.get("range") or 0), "color": str(p.get("color") or "")[:9], "intensity": float(p.get("intensity") or 1)})
        except (ValueError, TypeError, KeyError):
            continue
    env = d.get("environment") or {}
    return {"ppg": ppg, "cols": cols, "rows": rows, "image": img, "walls": lines("line_of_sight"), "objects": lines("objects_line_of_sight"),
            "doors": doors, "lights": lights[:500], "ambient": str(env.get("ambient_light") or "")[:9], "baked": bool(env.get("baked_lighting"))}, None


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def rows_of(mid):
        cache = g.setdefault("_vtt_walls", {})
        if mid not in cache:
            cache[mid] = [dict(r) for r in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ? ORDER BY id", (mid,))]
        return cache[mid]

    def forget(mid):
        (g.get("_vtt_walls") or {}).pop(mid, None)

    def seg(w):
        return [w["x1"], w["y1"], w["x2"], w["y2"]]

    def stamp(mid):
        r = get_db().execute("SELECT COUNT(*), COALESCE(MAX(rev), 0) FROM vtt_walls WHERE map_id = ?", (mid,)).fetchone()
        return f"{r[0]}.{r[1]}"

    K.wall_stamp = stamp

    def wall_block(m, gd, cells, offs):
        """Первая преграда на пути по клеткам: (номер шага, строка преграды) или None."""
        ws = [w for w in rows_of(m["id"]) if blocks(w)]
        hit = G.path_wall(gd, cells, [seg(w) for w in ws], offs)
        return (hit[0], ws[hit[1]]) if hit else None

    def wall_low(m, gd, cells, offs):
        """Клетки пути, в которые входят через низкую преграду (стол, парапет): этот шаг — как по труднопроходимой."""
        lows = [seg(w) for w in rows_of(m["id"]) if w["kind"] == "low"]
        if not lows:
            return set()
        return {tuple(cells[i]) for i in range(1, len(cells)) if G.step_wall(gd, cells[i - 1], cells[i], lows, offs) >= 0}

    K.wall_block, K.wall_low, K.wall_rows, K.wall_seg = wall_block, wall_low, rows_of, seg

    def door_visible(w, m):
        """Видна ли дверь игрокам: обычная (не тайная) и хотя бы с одной стороны от неё туман открыт."""
        if w["kind"] != "door":
            return False
        if K.fog_mode(m) == "none":
            return True
        mx, my = (w["x1"] + w["x2"]) / 2, (w["y1"] + w["y2"]) / 2
        ln = math.hypot(w["x2"] - w["x1"], w["y2"] - w["y1"]) or 1.0
        nx, ny = -(w["y2"] - w["y1"]) / ln, (w["x2"] - w["x1"]) / ln
        half = (m["grid_px"] or 70.0) / 2
        return any(not K.fog_closed_at(m, x, y) for x, y in ((mx, my), (mx + nx * half, my + ny * half), (mx - nx * half, my - ny * half)))

    def view(out, m, role):
        """Преграды в состоянии поля: Мастеру — все, игроку и ТВ — только видимые двери (заперта ли — не сообщается)."""
        ws = rows_of(m["id"])
        if role == "gm":
            out["walls"] = [{"id": w["id"], "s": [round(v, 2) for v in seg(w)], "k": w["kind"], "f": w["flags"], "d": w["door"],
                             "pick": w["dc_pick"], "brk": w["dc_break"], "src": w["src"], "find": w["dc_find"], "hp": w["hp"], "hpm": w["hp_max"], "ac": w["ac"]} for w in ws]
        else:
            out["doors"] = [{"id": w["id"], "s": [round(v, 2) for v in seg(w)], "open": w["door"] in ("open", "broken")} for w in ws if door_visible(w, m)]

    K.wall_view = view
    a.vtt_K, K.door_visible = K, door_visible          # для turntables/breakables.py: прочность преград и удары по ним

    # ---------------- запись ----------------
    def wkeys(mid, ids):
        if not ids:
            return {}
        q = get_db().execute(f"SELECT * FROM vtt_walls WHERE map_id = ? AND id IN ({','.join('?' * len(ids))})", (mid, *ids))
        return {f"w{r['id']}": dict(r) for r in q}

    def insert(mid, s, kind="wall", door="", src="", flags=None, pick=None, brk=None):
        return get_db().execute("INSERT INTO vtt_walls (map_id, x1, y1, x2, y2, kind, flags, door, dc_pick, dc_break, src) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (mid, s[0], s[1], s[2], s[3], kind, KINDS[kind][1] if flags is None else flags,
                                 (door or "closed") if kind in DOORS else "", pick, brk, src)).lastrowid

    K.wall_insert = insert

    def clean_seg(m, s):
        px = m["grid_px"] or 70.0
        try:
            v = [round(float(x), 2) for x in s[:4]]
        except (ValueError, TypeError):
            return None
        if len(v) != 4 or not all(math.isfinite(x) for x in v):
            return None
        if not (-10 * px <= v[0] <= m["w"] + 10 * px and -10 * px <= v[2] <= m["w"] + 10 * px and -10 * px <= v[1] <= m["h"] + 10 * px and -10 * px <= v[3] <= m["h"] + 10 * px):
            return None
        return v if math.hypot(v[2] - v[0], v[3] - v[1]) >= 2 else None

    def restore(m, key, row):
        """Отмена и повтор поля: вернуть или убрать преграду (ключ «w<номер>»)."""
        db = get_db()
        if row is None:
            db.execute("DELETE FROM vtt_walls WHERE id = ? AND map_id = ?", (int(key[1:]), m["id"]))
        else:
            db.execute(f"INSERT OR REPLACE INTO vtt_walls ({', '.join(WALL_COLS)}) VALUES ({', '.join('?' * len(WALL_COLS))})", [row.get(k) for k in WALL_COLS])
        forget(m["id"])

    K.wall_restore = restore

    def finish(m, c, before, after, label, **extra):
        forget(m["id"])
        if getattr(K, "aoe_refresh", None):
            K.aoe_refresh(m)                  # стена или дверь изменилась — у стоящих областей другие задетые клетки
        K.write_op(m, "edit", [], before, after, label)
        return K.done(m, c, request.form.get("since", type=int), **extra)

    def my_token(m, c, w, uid, info):
        """Фишка игрока, ближайшая к двери, и расстояние до двери в пикселях."""
        best = None
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (m["id"],)):
            i = info.get(t["actor"]) or {}
            if not ((t["actor"].startswith("pc:") and i.get("owner") == uid) or uid in (jload(t["data"]).get("controllers") or [])):
                continue
            d = G.seg_dist(t["x"], t["y"], *seg(w)) - G.SIZES.get(t["size"], 1) * (m["grid_px"] or 70.0) / 2
            if best is None or d < best[1]:
                best = (dict(t), d)
        return best

    def player_door(m, c):
        """Игрок открывает или закрывает дверь рядом со своей фишкой (в бою — в свой ход). Запертая — заявка Мастеру."""
        db, f, uid = get_db(), request.form, a.current_user()["id"]
        w = next((x for x in rows_of(m["id"]) if x["id"] == f.get("id", type=int)), None)
        noticed = w is not None and w["kind"] == "secret" and db.execute(
            "SELECT 1 FROM vtt_noticed n JOIN characters ch ON ch.id = n.character_id WHERE n.kind = 'wall' AND n.obj_id = ? AND n.ok = 1 AND ch.owner_id = ?", (w["id"], uid)).fetchone()
        if w is None or not (door_visible(w, m) or noticed):          # тайную дверь открывает тот, чей герой её заметил
            return K.fail("Дверь не найдена.", 409, "gone")
        if w["door"] == "broken":
            return K.fail("Дверь сломана, проход свободен.", 409, "state")
        if not K.vtt_rules(c).get("doors_players", True):
            return K.fail("Двери открывает Мастер. Скажите ему.", 403, "gm_only")
        info, ctx = K.actors(m["campaign_id"], "pl")["info"], K.play_context(m)
        mine = my_token(m, c, w, uid, info)
        if mine is None:
            return K.fail("Вашей фишки нет на этом поле.", 403, "foreign")
        t, dist = mine
        why = K.cannot_move(t, m, c, ctx, info, uid)
        if why:
            return K.fail(why[1], 403, why[0])
        if dist > (m["grid_px"] or 70.0) * 1.05:
            return K.fail("Подойдите к двери: до неё должно быть не больше 5 футов.", 409, "far")
        who = (info.get(t["actor"]) or {}).get("name") or K.token_name(t)
        if w["door"] == "locked":
            db.execute("DELETE FROM vtt_requests WHERE map_id = ? AND kind = 'door' AND token_id = ? AND status = 'wait'", (m["id"], t["id"]))
            db.execute("INSERT INTO vtt_requests (map_id, user_id, token_id, kind, data, created_at) VALUES (?, ?, ?, 'door', ?, ?)",
                       (m["id"], uid, t["id"], json.dumps({"x": (w["x1"] + w["x2"]) / 2, "y": (w["y1"] + w["y2"]) / 2, "base": t["rev"], "who": who, "wall": w["id"]},
                                                         ensure_ascii=False), time.time()))
            K.write_op(m, "req", [], label="")
            return K.done(m, c, f.get("since", type=int), locked=True)
        new = "closed" if w["door"] == "open" else "open"
        before = wkeys(m["id"], [w["id"]])
        db.execute("UPDATE vtt_walls SET door = ? WHERE id = ?", (new, w["id"]))
        return finish(m, c, before, wkeys(m["id"], [w["id"]]), f"{who} {'открывает' if new == 'open' else 'закрывает'} дверь", door=new)

    def door_request(m, c, r, act):
        """Мастер отвечает на «игрок пробует запертую дверь»: открыть или отказать."""
        db = get_db()
        d = jload(r["data"])
        db.execute("UPDATE vtt_requests SET status = ? WHERE id = ?", ("ok" if act == "ok" else "no", r["id"]))
        if act != "ok":
            K.write_op(m, "req", [], label="")
            return K.done(m, c, request.form.get("since", type=int))
        before = wkeys(m["id"], [d.get("wall") or 0])
        if not before:
            db.commit()
            return K.fail("Двери уже нет.", 409, "gone")
        db.execute("UPDATE vtt_walls SET door = 'open' WHERE id = ?", (d["wall"],))
        return finish(m, c, before, wkeys(m["id"], [d["wall"]]), f"Дверь открыта: {d.get('who', '')}")

    K.door_request = door_request

    @app.route("/map/<int:mid>/wall", methods=["POST"])
    @a.login_required
    def vtt_wall(mid):
        m, c, role = K.get_field(mid)
        db, f = get_db(), request.form
        act = f.get("action", "")
        if act == "door" and role == "pl":
            return player_door(m, c)
        if role != "gm":
            abort(403)
        try:
            ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:MAX_ADD]
        except (ValueError, TypeError):
            ids = []
        if f.get("id", type=int):
            ids = [f.get("id", type=int)]
        kind = f.get("kind") if f.get("kind") in KINDS else None
        if act == "add":
            try:
                segs = [clean_seg(m, s) for s in json.loads(f.get("segs") or "[]")[:MAX_ADD]]
            except (ValueError, TypeError):
                segs = []
            segs = [s for s in segs if s]
            if not segs:
                return K.fail("Стена слишком короткая, проведите её длиннее.")
            if len(rows_of(mid)) + len(segs) > MAX_WALLS:
                return K.fail(f"На поле слишком много стен (больше {MAX_WALLS}).", 409, "many")
            new = [insert(mid, s, kind or "wall") for s in segs]
            name = KINDS[kind or "wall"][0]
            return finish(m, c, {f"w{i}": None for i in new}, wkeys(mid, new), f"{name}: +{len(new)}" if len(new) > 1 else f"{name} поставлена", ids=new)
        if act == "from_rooms":
            have = {tuple(round(v) for v in seg(w)) for w in rows_of(mid)}
            new = []
            for r in db.execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room' ORDER BY id", (mid,)).fetchall():
                s = jload(r["geom"])
                pts = [[s["x"], s["y"]], [s["x"] + s["w"], s["y"]], [s["x"] + s["w"], s["y"] + s["h"]], [s["x"], s["y"] + s["h"]]] if s.get("t") == "rect" else s.get("p") if s.get("t") == "poly" else []
                for p, q in zip(pts, pts[1:] + pts[:1]):
                    v = clean_seg(m, [p[0], p[1], q[0], q[1]])
                    if not v:
                        continue
                    key, rkey = tuple(round(x) for x in v), tuple(round(x) for x in v[2:] + v[:2])
                    if key not in have and rkey not in have and len(rows_of(mid)) + len(new) < MAX_WALLS:
                        have.add(key)
                        new.append(insert(mid, v, "wall", src="room"))
            if not new:
                return K.fail("Новых стен не получилось: комнат тумана нет или стены по ним уже стоят.", 409, "empty")
            return finish(m, c, {f"w{i}": None for i in new}, wkeys(mid, new), f"Стены из комнат тумана: +{len(new)}", ids=new)
        if act == "auto":                     # стены по картинке (turntables/vtt_autowalls.py): только черновик, базу не трогаем
            try:
                taps = [[float(p[0]), float(p[1])] for p in json.loads(f.get("taps") or "[]")][:8]
            except (ValueError, TypeError, IndexError, KeyError):
                taps = []
            taps = [p for p in taps if all(math.isfinite(v) for v in p) and 0 <= p[0] <= m["w"] and 0 <= p[1] <= m["h"]]
            if not taps:
                return K.fail("Коснитесь стены на карте.")
            path = os.path.join(a.MAP_DIR, m["file"] or "")
            if not m["file"] or not os.path.isfile(path):
                return K.fail("Картинки поля нет на диске.", 409, "nofile")
            try:
                from . import vtt_autowalls as AW
                AW._np()
            except ImportError:
                return K.fail("Для поиска стен нужны библиотеки numpy и OpenCV: поставьте зависимости сайта из requirements.txt.", 409, "nolib")
            cell = ((m["grid_px"] or 0) + (m["grid_px_y"] or m["grid_px"] or 0)) / 2 if m["grid_type"] != "none" and m["grid_px"] else 70.0
            r = AW.detect(path, (m["w"], m["h"], cell), taps)
            if not r["samples"]:
                return K.fail("Здесь не видно стены: коснитесь самой стены, а не пола рядом с ней.", 409, "nowall")
            have, tol = [seg(w) for w in rows_of(mid)], cell * .2

            def known(s):                     # уже стоит на поле — в черновик не берём
                return all(any(G.seg_dist(s[0] + (s[2] - s[0]) * t, s[1] + (s[3] - s[1]) * t, *h) < tol for h in have) for t in (0, .25, .5, .75, 1))
            walls = [s for s in r["walls"] if not known(s)][:MAX_ADD]
            doors = [s for s in r["doors"] if not known(s)][:MAX_ADD]
            return {"ok": True, "walls": walls, "doors": doors, "samples": r["samples"], "taps": len(taps)}
        if act == "auto_add":
            try:
                ws = [clean_seg(m, s) for s in json.loads(f.get("walls") or "[]")[:MAX_ADD]]
                ds = [clean_seg(m, s) for s in json.loads(f.get("doors") or "[]")[:MAX_ADD]]
            except (ValueError, TypeError):
                ws, ds = [], []
            ws, ds = [s for s in ws if s], [s for s in ds if s]
            if not ws and not ds:
                return K.fail("Не выбрано ни одной стены.")
            if len(rows_of(mid)) + len(ws) + len(ds) > MAX_WALLS:
                return K.fail(f"На поле слишком много стен (больше {MAX_WALLS}).", 409, "many")
            new = [insert(mid, s, "wall", src="auto") for s in ws] + [insert(mid, s, "door", src="auto") for s in ds]
            return finish(m, c, {f"w{i}": None for i in new}, wkeys(mid, new), f"Стены по картинке: +{len(new)}", ids=new)
        if act == "clear":
            before = wkeys(mid, [w["id"] for w in rows_of(mid)])
            if not before:
                return K.fail("Стен на поле нет.", 409, "empty")
            db.execute("DELETE FROM vtt_walls WHERE map_id = ?", (mid,))
            return finish(m, c, before, {k: None for k in before}, f"Все стены убраны: {len(before)}")
        before = wkeys(mid, ids)
        if not before:
            return K.fail("Стена не найдена. Возможно, её уже убрали.", 409, "gone")
        ids = [int(k[1:]) for k in before]
        marks = ",".join("?" * len(ids))
        if act == "del":
            db.execute(f"DELETE FROM vtt_walls WHERE id IN ({marks})", ids)
            return finish(m, c, before, {k: None for k in before}, f"Стены убраны: {len(ids)}" if len(ids) > 1 else f"{KINDS[next(iter(before.values()))['kind']][0]} убрана")
        if act == "door":               # Мастер: открыть, закрыть, запереть
            state = f.get("state")
            w = next(iter(before.values()))
            if w["kind"] not in DOORS:
                return K.fail("Это не дверь.", 409, "state")
            if state not in ("open", "closed", "locked"):
                state = "closed" if w["door"] == "open" else "open"
            db.execute(f"UPDATE vtt_walls SET door = ? WHERE id IN ({marks}) AND kind IN ('door', 'secret')", (state, *ids))
            db.execute("DELETE FROM vtt_requests WHERE map_id = ? AND kind = 'door' AND status = 'wait'", (mid,))
            return finish(m, c, before, wkeys(mid, ids), f"{KINDS[w['kind']][0]} {STATES[state]}")
        if act == "hit":                # урон по двери или стене с прочностью: на 0 дверь сломана, стена — пролом
            w = next(iter(before.values()))
            dmg = f.get("dmg", type=int)
            if not w["hp_max"] or dmg is None or dmg <= 0:
                return K.fail("У этой преграды не заданы хиты или не указан урон.", 409, "state")
            dmg, why = a.break_soak(w, m["campaign_id"], dmg, f.get("dt", ""))          # порог урона и защита (turntables/breakables.py)
            if not dmg:
                return K.fail(why, 409, "soak")
            left = max(0, (w["hp"] or 0) - dmg)
            name = KINDS[w["kind"]][0]
            if left > 0:
                db.execute("UPDATE vtt_walls SET hp = ? WHERE id = ?", (left, w["id"]))
                return finish(m, c, before, wkeys(mid, ids), f"{name}: −{dmg} хитов (осталось {left} из {w['hp_max']})")
            a.break_fallen(w, m["campaign_id"])
            if w["kind"] in DOORS:
                db.execute("UPDATE vtt_walls SET hp = 0, door = 'broken', kind = 'door' WHERE id = ?", (w["id"],))
                return finish(m, c, before, wkeys(mid, ids), f"{name} сломана, проход открыт")
            db.execute("DELETE FROM vtt_walls WHERE id = ?", (w["id"],))
            return finish(m, c, before, {k: None for k in before}, f"{name} проломлена")
        if act == "reveal":             # тайная дверь становится обычной: игроки видят её значок
            db.execute(f"UPDATE vtt_walls SET kind = 'door' WHERE id IN ({marks}) AND kind = 'secret'", ids)
            return finish(m, c, before, wkeys(mid, ids), "Тайная дверь показана игрокам")
        if act == "door_here":
            w = next(iter(before.values()))
            x, y = f.get("x", type=float), f.get("y", type=float)
            if x is None or y is None:
                return K.fail("Не удалось определить место двери.")
            parts = split_for_door(m, w, x, y)
            dkind = kind if kind in DOORS or kind == "window" else "door"
            db.execute("DELETE FROM vtt_walls WHERE id = ?", (w["id"],))
            new = []
            for s, is_door in parts:
                new.append(insert(mid, s, dkind if is_door else w["kind"], src=w["src"], flags=None if is_door else w["flags"]))
                if not is_door and w["hp_max"]:          # остатки стены так же прочны
                    db.execute("UPDATE vtt_walls SET hp = ?, hp_max = ?, ac = ?, tough = ? WHERE id = ?", (w["hp"], w["hp_max"], w["ac"], w["tough"], new[-1]))
            after = wkeys(mid, new)
            after[f"w{w['id']}"] = None
            before.update({k: None for k in after if k not in before})
            return finish(m, c, before, after, f"{KINDS[dkind][0]} поставлена в стену", ids=new)
        if act == "edit":
            sets, args = [], []
            if kind:
                sets += ["kind = ?", "flags = ?"]
                args += [kind, KINDS[kind][1]]
                if kind in DOORS:
                    sets.append("door = CASE WHEN door = '' THEN 'closed' ELSE door END")
                else:
                    sets.append("door = ''")
            if f.get("flags") is not None and not kind:
                fl = f.get("flags", type=int)
                if fl is None or not (0 <= fl <= 15):
                    return K.fail("Не удалось прочитать галочки преграды.")
                sets.append("flags = ?")
                args.append(fl)
            for col, name in (("dc_pick", "pick"), ("dc_break", "brk"), ("dc_find", "find"), ("ac", "ac")):
                if f.get(name) is not None:
                    v = f.get(name, type=int)
                    sets.append(f"{col} = ?")
                    args.append(v if v is not None and 1 <= v <= 40 else None)
            if f.get("hp") is not None:        # прочность: хиты (Руководство Мастера, с. 246–247); пусто — без прочности
                v = f.get("hp", type=int)
                v = v if v is not None and 1 <= v <= 10000 else None
                sets += ["hp = ?", "hp_max = ?"]
                args += [v, v]
            if sets:
                db.execute(f"UPDATE vtt_walls SET {', '.join(sets)} WHERE id IN ({marks})", (*args, *ids))
            try:
                pts = {int(k): clean_seg(m, v) for k, v in json.loads(f.get("pts") or "{}").items()}
            except (ValueError, TypeError, AttributeError):
                pts = {}
            for i, s in pts.items():
                if s and i in ids:
                    db.execute("UPDATE vtt_walls SET x1 = ?, y1 = ?, x2 = ?, y2 = ? WHERE id = ?", (*s, i))
            if not sets and not pts:
                return K.fail("Нечего менять.")
            label = (f"Преграды ({len(ids)}): " if len(ids) > 1 else "Преграда: ") + (KINDS[kind][0].lower() if kind else "сдвинута" if pts else "изменена")
            return finish(m, c, before, wkeys(mid, ids), label)
        return K.fail("Неизвестное действие.")

    def split_for_door(m, w, x, y):
        """Режет стену под дверь шириной в клетку у точки касания: [(отрезок, это дверь)]. Короткая стена целиком становится дверью."""
        ax, ay, bx, by = seg(w)
        ln = math.hypot(bx - ax, by - ay)
        px = m["grid_px"] or 70.0
        width = px if abs(bx - ax) >= abs(by - ay) else (m["grid_px_y"] or px)
        if ln <= width * 1.25:
            return [([ax, ay, bx, by], True)]
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        d0 = max(0.0, min(ln - width, ((x - ax) * ux + (y - ay) * uy) - width / 2))
        if m["grid_type"] == "square" and (abs(ux) < 1e-6 or abs(uy) < 1e-6):      # стена по линии сетки: дверь встаёт ровно в клетку
            off = (m["grid_ox"] or 0.0) if abs(uy) < 1e-6 else (m["grid_oy"] or 0.0)
            start = (ax if abs(uy) < 1e-6 else ay) + (ux if abs(uy) < 1e-6 else uy) * d0
            snapped = off + round((start - off) / width) * width
            d0 = max(0.0, min(ln - width, (snapped - (ax if abs(uy) < 1e-6 else ay)) * (ux if abs(uy) < 1e-6 else uy)))
        p1, p2 = (ax + ux * d0, ay + uy * d0), (ax + ux * (d0 + width), ay + uy * (d0 + width))
        out = []
        if d0 >= 2:
            out.append(([ax, ay, round(p1[0], 2), round(p1[1], 2)], False))
        out.append(([round(p1[0], 2), round(p1[1], 2), round(p2[0], 2), round(p2[1], 2)], True))
        if ln - d0 - width >= 2:
            out.append(([round(p2[0], 2), round(p2[1], 2), bx, by], False))
        return out

    # ---------------- Universal VTT ----------------
    def import_uvtt(cid, title, raw, filename):
        """Создаёт поле из файла Universal VTT. Возвращает (номер поля, сводка, есть ли в сводке оговорки) или (None, текст ошибки, False)."""
        if len(raw) > MAX_UVTT:
            return None, "Файл больше 80 МБ.", False
        d, err = parse_uvtt(raw)
        if err:
            return None, err, False
        err = K.check_image(d["image"])
        if err:
            return None, "Картинка в файле повреждена." if "прочитать" in err else err, False
        db = get_db()
        mid = K.save_field(cid, title, d["image"], image_ext(d["image"]), filename="", aligned=True, grid_px=d["ppg"])
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
        k = d["ppg"]
        if d["cols"] > 0 and abs(m["w"] / d["cols"] - k) > .5:          # картинка другого размера, чем обещает файл: клетка — по картинке
            k = m["w"] / d["cols"]
        st = jload(m["settings"])
        st["uvtt"] = {"ambient": d["ambient"], "baked": d["baked"]}
        db.execute("UPDATE campaign_maps SET grid_px = ?, settings = ? WHERE id = ?", (k, json.dumps(st, ensure_ascii=False), mid))
        warn = K.import_lights(mid, [dict(p, x=round(p["x"] * k, 1), y=round(p["y"] * k, 1)) for p in d["lights"]], d["ambient"])
        n = {"walls": 0, "doors": 0}
        for key, src in (("walls", "uvtt"), ("objects", "uvtt-obj")):
            for s in d[key][:MAX_WALLS]:
                v = clean_seg(m, [x * k for x in s])
                if v and n["walls"] + n["doors"] < MAX_WALLS:
                    insert(mid, v, "wall", src=src)
                    n["walls"] += 1
        for s in d["doors"]:
            v = clean_seg(m, [x * k for x in s[:4]])
            if v and n["walls"] + n["doors"] < MAX_WALLS:
                insert(mid, v, "door", door="closed" if s[4] else "open", src="uvtt")
                n["doors"] += 1
        cols, rows = round(m["w"] / k), round(m["h"] / k)
        took, total = n["walls"] + n["doors"], len(d["walls"]) + len(d["objects"]) + len(d["doors"])
        if took >= MAX_WALLS and total > took:          # молча отбрасывать нельзя: без части стен герои увидят лишнее
            warn.insert(0, f"Стен и дверей в файле {total} — взяты первые {MAX_WALLS}: больше поле не держит.")
        elif took > WALL_BUDGET:
            warn.insert(0, f"Стен и дверей больше {WALL_BUDGET} ({took}): зрение будет считаться заметно дольше.")
        return mid, (f"Universal VTT: стен {n['walls']}, дверей {n['doors']}, источников света {min(len(d['lights']), K.max_lights)}, "
                     f"клетка {k:g} px, поле {cols} × {rows} клеток. Туман по зрению. Проверьте двери (тайные отметьте вручную) и радиусы света."
                     + "".join(" " + w for w in warn)), bool(warn)

    K.import_uvtt = import_uvtt

    @app.route("/map/<int:mid>/uvtt")
    @a.admin_required
    def vtt_uvtt(mid):
        """Выгрузка поля в Universal VTT: картинка, сетка, стены и двери — файл откроют другие столы."""
        m, c = K.gm_field(mid)
        with open(os.path.join(a.MAP_DIR, m["file"]), "rb") as fh:
            img = fh.read()
        k = m["grid_px"] or 70.0
        ws = rows_of(mid)

        def p(x, y):
            return {"x": round(x / k, 4), "y": round(y / k, 4)}
        st = jload(m["settings"]).get("uvtt") or {}
        out = {"format": 0.3, "resolution": {"map_origin": {"x": 0, "y": 0}, "map_size": {"x": round(m["w"] / k, 3), "y": round(m["h"] / k, 3)}, "pixels_per_grid": round(k, 3)},
               "line_of_sight": [[p(w["x1"], w["y1"]), p(w["x2"], w["y2"])] for w in ws if w["kind"] not in DOORS and w["flags"] & SIGHT and w["src"] != "uvtt-obj"],
               "objects_line_of_sight": [[p(w["x1"], w["y1"]), p(w["x2"], w["y2"])] for w in ws if w["kind"] not in DOORS and w["flags"] & SIGHT and w["src"] == "uvtt-obj"],
               "portals": [{"position": p((w["x1"] + w["x2"]) / 2, (w["y1"] + w["y2"]) / 2), "bounds": [p(w["x1"], w["y1"]), p(w["x2"], w["y2"])],
                            "rotation": round(math.atan2(w["y2"] - w["y1"], w["x2"] - w["x1"]), 4), "closed": w["door"] not in ("open", "broken"), "freestanding": False}
                           for w in ws if w["kind"] in DOORS],
               "environment": {"baked_lighting": bool(st.get("baked")), "ambient_light": st.get("ambient") or "ffffffff"},
               "lights": [{"position": p(q["x"], q["y"]), "range": round((q["bright"] + q["dim"]) / (m["grid_ft"] or 5), 3), "intensity": 1, "color": q["color"] or "ffffffff", "shadows": True}
                          for q in K.light_rows(mid) if q["kind"] == "light"],
               "image": base64.b64encode(img).decode("ascii")}
        name = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in m["title"]).strip() or "field"
        return Response(json.dumps(out, ensure_ascii=False), mimetype="application/json",
                        headers={"Content-Disposition": f"attachment; filename=\"field.dd2vtt\"; filename*=UTF-8''{quote(name)}.dd2vtt"})

    def copy_walls(src_mid, dst_mid):
        for w in rows_of(src_mid):
            insert(dst_mid, seg(w), w["kind"], door=w["door"], src=w["src"], flags=w["flags"], pick=w["dc_pick"], brk=w["dc_break"])

    K.copy_walls = copy_walls
    K.player_door = player_door
