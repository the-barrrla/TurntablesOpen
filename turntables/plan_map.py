"""Подземелья, пещеры, дома, корабли, замки: план места и поля боя, которые сайт делает из него.

План — данные (static/plan/plan.js): этажи, комнаты, ходы, двери, обстановка, свет и места, где ждут враги, клад и ловушки.
Строит, рисует и правит его браузер Мастера. Сюда приходят сам план, картинка каждого этажа и «выгрузка» этажа (PLAN.field):
отрезки стен, двери, свет, комнаты тумана, местность, лестницы и места обитателей — всё в клетках.

Каждый этаж — обычное поле боя (turntables/vtt.py). При первом сохранении сайт ставит на него стены и двери, свет, комнаты,
местность, переходы между этажами, стартовую зону, врагов под отряд, клад и ловушки (turntables/plan_stock.py). При следующих
меняет только своё (src = 'plan'): фишки, клад, открытые двери и всё, что Мастер добавил на поле рукой, остаётся.
"""
import gzip
import io
import json
import math
import os
import random
import re
import shutil
import uuid
import zlib

from flask import abort, make_response, redirect, render_template, request, url_for

from . import plan_stock as PS
from . import vtt_geom as G
from .vtt_fog import MAX_ROOMS, clean_shape

SCHEMA = """
CREATE TABLE IF NOT EXISTS map_plans (         -- план места: подземелье, пещера, дом, корабль, замок
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'dungeon',
    data        BLOB NOT NULL,                 -- план (static/plan/plan.js), JSON под gzip
    rev         INTEGER NOT NULL DEFAULT 1,
    house       TEXT NOT NULL DEFAULT '',      -- чей это план: «карта:дом» города (turntables/town_map.py)
    updated_at  TEXT NOT NULL,
    party       TEXT NOT NULL DEFAULT ''       -- «героев уровень», если Мастер задал отряд в окне построения сам; пусто — герои кампании
);
CREATE TABLE IF NOT EXISTS map_plan_floors (   -- какой этаж каким полем стал
    plan_id INTEGER NOT NULL REFERENCES map_plans(id) ON DELETE CASCADE,
    n       INTEGER NOT NULL,
    map_id  INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    placed  TEXT NOT NULL DEFAULT '[]',        -- номера мест, где враги, клад и ловушки уже стоят
    PRIMARY KEY (plan_id, n)
);
CREATE INDEX IF NOT EXISTS map_plan_floors_map ON map_plan_floors (map_id);
"""
MAX_DATA, MAX_PIC, MAX_FLOORS, MAX_SIDE = 6 * 1024 * 1024, 30 * 1024 * 1024, 8, 140
MAX_WALLS, MAX_THINGS = 5500, 400
MAX_OUTLINE = 4000          # точек у области плана: «Снаружи» обходит все стены и круглые башни замка — это сотни точек, у тумана предел 200
KINDS = {"dungeon": "Подземелье", "cave": "Пещеры", "road": "Стычка в дороге", "house": "Дом", "sewer": "Ходы под городом", "ship": "Корабль", "castle": "Замок"}
WALLS = ("wall", "low", "window", "grate")
ZONES = {"water": "water", "deep": "deep", "rough": "difficult", "pit": "pit", "ice": "ice"}
FILES = ("plan", "gen", "things", "draw", "land", "wild", "house", "sewer", "ship", "castle", "ops", "editor", "start")          # static/plan: порядок подключения
LAMP = {"#7fc4e8": "Синий огонь", "#6fe0b4": "Светящиеся грибы", "#b48cff": "Кристаллы", "#ff6a4e": "Багровый огонь"}
SOFT = {"rug", "circle", "coins", "blood", "web", "rail", "bones", "rubble", "fungus", "bridge", "stones", "net"}          # по этой обстановке ходят
ROAM = ("dungeon", "cave", "sewer", "castle")          # где бродят чудовища
ROAM_DC = 18                                   # «Случайные встречи» Руководства Мастера: встреча при 18 и выше на к20


def upgrade(db):
    db.executescript(SCHEMA)
    if "party" not in {r[1] for r in db.execute("PRAGMA table_info(map_plans)")}:
        db.execute("ALTER TABLE map_plans ADD COLUMN party TEXT NOT NULL DEFAULT ''")


class BadPlan(ValueError):
    pass


def read_plan(raw):
    """План из браузера → словарь. Чужое и испорченное не пускаем."""
    try:
        if raw[:2] == b"\x1f\x8b":
            raw = zlib.decompressobj(31).decompress(raw, MAX_DATA + 1)
        if len(raw) > MAX_DATA:
            raise BadPlan("План слишком большой.")
        p = json.loads(raw.decode("utf-8"))
    except (zlib.error, UnicodeDecodeError, ValueError, EOFError) as e:
        raise e if isinstance(e, BadPlan) else BadPlan("План не прочитался.")
    fl = p.get("floors") if isinstance(p, dict) else None
    if not isinstance(fl, list) or not 1 <= len(fl) <= MAX_FLOORS or p.get("kind") not in KINDS:
        raise BadPlan("Это не план подземелья.")
    for f in fl:
        if not isinstance(f, dict) or not all(isinstance(f.get(k), int) and 4 <= f[k] <= MAX_SIDE for k in ("W", "H")) or not isinstance(f.get("areas"), list):
            raise BadPlan("Это не план подземелья.")
    return p


def pack(p):
    return gzip.compress(json.dumps(p, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6)


def unpack(blob):
    return json.loads(gzip.decompress(blob))


def num(v, lo=-10, hi=MAX_SIDE + 10):
    v = float(v)
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError
    return v


def cells(L, f, cap=20000):
    """Список клеток выгрузки: внутри поля, без повторов."""
    out = set()
    for q in (L or [])[:cap]:
        x, y = int(q[0]), int(q[1])
        if 0 <= x < f["W"] and 0 <= y < f["H"]:
            out.add((x, y))
    return sorted(out)


def read_floor(d):
    """Выгрузка этажа (PLAN.field) → проверенные числа. Ошибка в чём угодно — отказ целиком: половина стен хуже, чем ни одной."""
    try:
        f = {"W": int(d["W"]), "H": int(d["H"]), "name": str(d.get("name") or "")[:40]}
        if not (4 <= f["W"] <= MAX_SIDE and 4 <= f["H"] <= MAX_SIDE):
            raise ValueError
        f["walls"] = [[num(v) for v in w[:4]] + [w[4] if w[4] in WALLS else "wall"] for w in d["walls"][:MAX_WALLS]]
        f["doors"] = [{"i": int(q["i"]), "s": [num(v) for v in q["s"][:4]], "k": q["k"] if q["k"] in ("door", "lock", "secret", "grate") else "door"} for q in d["doors"][:MAX_THINGS]]
        f["lights"] = [{"i": int(q["i"]), "x": num(q["x"]), "y": num(q["y"]), "r": num(q["r"], .2, 40), "c": q["c"] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(q.get("c") or "")) else ""} for q in d["lights"][:MAX_THINGS]]
        f["rooms"] = [{"k": str(q["k"])[:20], "n": " ".join(str(q.get("n") or "").split())[:60], "s": q["s"], "open": bool(q.get("open"))} for q in d["rooms"][:MAX_ROOMS]]
        f["zones"] = {ZONES[k]: cells(v, f) for k, v in d["zones"].items() if k in ZONES}
        f["start"] = cells(d.get("start"), f)
        f["light"] = d.get("light") if d.get("light") in ("bright", "dim", "dark") else ""
        f["stairs"] = [{"i": int(q["i"]), "to": int(q["to"]), "c": cells(q["c"], f)} for q in d["stairs"][:40]]
        f["spots"] = [{"i": int(q["i"]), "k": q["k"], "x": num(q["x"]), "y": num(q["y"]), "v": max(1, min(3, int(q.get("v") or 1))), "n": str(q.get("n") or "")[:60],
                       "c": [(int(c[0]), int(c[1])) for c in q["c"][:200]]} for q in d["spots"][:MAX_THINGS] if q["k"] in ("foe", "boss", "trap", "cache")]
        f["roam"] = cells(d.get("roam"), f, 200)
    except (KeyError, TypeError, ValueError, IndexError):
        raise BadPlan("План не прочитался. Откройте его заново.") from None
    for q in f["rooms"]:
        if isinstance(q["s"], dict) and q["s"].get("t") == "poly" and len(q["s"].get("p") or ()) > MAX_OUTLINE:          # не резать молча: половина контура хуже отказа
            raise BadPlan(f"У области «{q['n'] or 'без названия'}» слишком сложные очертания: их не записать. Упростите стены и попробуйте ещё раз.")
    return f


def shape_px(s, k):
    """Фигура комнаты: клетки → пиксели картинки (виды фигур — как у тумана)."""
    t = s.get("t")
    if t == "rect":
        return {"t": "rect", "x": s["x"] * k, "y": s["y"] * k, "w": s["w"] * k, "h": s["h"] * k}
    if t == "round":
        return {"t": "circle", "x": s["x"] * k, "y": s["y"] * k, "r": s["r"] * k}
    if t == "poly":
        return {"t": "poly", "p": [[q[0] * k, q[1] * k] for q in s["p"]]}
    c = s.get("c") or []
    return {"t": "cells", "px": k, "py": k, "ox": 0, "oy": 0, "c": [[c[i], c[i + 1]] for i in range(0, len(c) - 1, 2)]}


def house_key(mid, town, spot):
    """Чей это план: карта, номер постройки города и дом. Город построили заново — дома другие, прежние планы к ним не относятся."""
    return f"{mid}:{town.get('seed') or 0}:{spot}"


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    # ---------- чтение ----------
    def need(pid):
        p = get_db().execute("SELECT * FROM map_plans WHERE id = ?", (pid,)).fetchone()
        if p is None:
            abort(404)
        a.get_campaign(p["campaign_id"])
        return p

    def floors_of(pid):
        return {r["n"]: r for r in get_db().execute("SELECT f.*, m.title FROM map_plan_floors f JOIN campaign_maps m ON m.id = f.map_id WHERE f.plan_id = ? ORDER BY f.n", (pid,))}

    def plan_of(mid):
        """План, по которому сделано поле: (строка плана, номер этажа) или None."""
        r = get_db().execute("SELECT plan_id, n FROM map_plan_floors WHERE map_id = ?", (mid,)).fetchone()
        return (get_db().execute("SELECT * FROM map_plans WHERE id = ?", (r["plan_id"],)).fetchone(), r["n"]) if r else None

    a.plan_of = K.plan_of = plan_of

    def party(cid):
        """Живые герои кампании: уровни и классы. Погибших, пропавших и покинувших отряд тут нет — как в окне «Начать бой на поле»."""
        hs = [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]
        return [int(ch["calc"].get("level") or 1) for ch in hs], [(ch["data"] or {}).get("class") or "" for ch in hs]

    def own_party(text):
        """«героев уровень» плана → (героев, уровень) или None."""
        try:
            n, lvl = (int(v) for v in str(text or "").split())
        except ValueError:
            return None
        return (n, lvl) if 1 <= n <= 12 and 1 <= lvl <= 20 else None

    def party_for(cid, kept=""):
        """Отряд, под который заселён план: свой, если Мастер задал его при построении, иначе герои кампании."""
        levels, classes = party(cid)
        own = own_party(kept)
        return ([own[1]] * own[0] if own else levels or [1] * 4), classes

    def read_party(cid, kept=""):
        """Отряд, под который подбираем врагов: из формы; в форме пусто — тот, что задан плану раньше (kept); иначе герои кампании.
        → (уровни, классы, что запомнить у плана: «героев уровень» или пусто)."""
        levels, classes = party(cid)
        got = own_party(f"{request.form.get('heroes', '')} {request.form.get('level', '')}")
        if got:          # числа из окна «Что построить»: те же, что у отряда кампании, — значит, Мастер их не менял
            kept = "" if got == (len(levels), round(sum(levels) / len(levels)) if levels else 0) else f"{got[0]} {got[1]}"
        return (*party_for(cid, kept), kept)

    # ---------- картинка ----------
    def read_pic(n, f):
        """Картинка этажа из формы: (байты, вид, точек на клетку)."""
        from PIL import Image
        up = request.files.get(f"pic{n}")
        if up is None:
            return None
        data = up.read(MAX_PIC + 1)
        try:
            with Image.open(io.BytesIO(data)) as im:
                kind, (w, h) = im.format, im.size
                im.verify()
        except Exception:
            raise BadPlan("Картинка этажа не дошла целиком. Попробуйте ещё раз.") from None
        k = w / f["W"]
        if kind not in ("WEBP", "PNG", "JPEG") or len(data) > MAX_PIC or not 12 <= k <= 200 or abs(h / f["H"] - k) > .6:
            raise BadPlan("Картинка этажа не подошла к плану.")
        return data, {"WEBP": "webp", "PNG": "png", "JPEG": "jpg"}[kind], k

    def swap_pic(m, pic):
        """Новая картинка поля вместо прежней: файл, экранные копии и размеры."""
        from .vtt import make_copies
        name = f"{uuid.uuid4().hex}.{pic[1]}"
        with open(os.path.join(a.MAP_DIR, name), "wb") as out:
            out.write(pic[0])
        files, w, h = make_copies(a.MAP_DIR, name)
        old = jload(m["files"])
        if old.get("video"):
            files["video"] = old["video"]
        get_db().execute("UPDATE campaign_maps SET file = ?, files = ?, w = ?, h = ? WHERE id = ?", (name, json.dumps(files), w, h, m["id"]))
        return m["file"]

    def drop_pic(name):
        if re.fullmatch(r"[0-9a-f]{32}\.\w{3,4}", name or ""):
            try:
                os.remove(os.path.join(a.MAP_DIR, name))
            except OSError:
                pass
            shutil.rmtree(os.path.join(a.MAP_DIR, name.rsplit(".", 1)[0]), ignore_errors=True)

    # ---------- этаж → поле ----------
    def shape_row(mid, layer, geom, props, vis="gm", shape="cells"):
        return get_db().execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                (mid, layer, shape, json.dumps(geom), json.dumps(props, ensure_ascii=False), vis, now(), now())).lastrowid

    def put_walls(m, f, k):
        """Стены заново; двери — по номерам: открытая, взломанная и найденная остаются такими, если в плане их вид не меняли."""
        db, mid = get_db(), m["id"]
        old = {r["obj_id"]: r for r in db.execute("SELECT * FROM vtt_walls WHERE map_id = ? AND src LIKE 'plan:%'", (mid,))}          # у двери src помнит её вид в плане
        db.execute("DELETE FROM vtt_walls WHERE map_id = ? AND src = 'plan'", (mid,))
        for w in f["walls"]:
            s = [round(v * k, 2) for v in w[:4]]
            if math.hypot(s[2] - s[0], s[3] - s[1]) >= .3:
                K.wall_insert(mid, s, w[4], src="plan")
        for d in f["doors"]:
            s, was = [round(v * k, 2) for v in d["s"]], old.pop(d["i"], None)
            if was is not None and was["src"] == "plan:" + d["k"]:
                db.execute("UPDATE vtt_walls SET x1 = ?, y1 = ?, x2 = ?, y2 = ? WHERE id = ?", (*s, was["id"]))
                continue
            if was is not None:
                db.execute("DELETE FROM vtt_walls WHERE id = ?", (was["id"],))
            wid = K.wall_insert(mid, s, "secret" if d["k"] == "secret" else "door", door="locked" if d["k"] == "lock" else "closed", src="plan:" + d["k"],
                                flags=1 if d["k"] == "grate" else None, pick=15 if d["k"] in ("lock", "grate") else None, brk=20 if d["k"] == "grate" else 18 if d["k"] == "lock" else None)
            db.execute("UPDATE vtt_walls SET obj_id = ?, dc_find = ? WHERE id = ?", (d["i"], 15 if d["k"] == "secret" else None, wid))
        for was in old.values():
            db.execute("DELETE FROM vtt_walls WHERE id = ?", (was["id"],))

    def put_lights(m, f, k):
        db, mid, ft = get_db(), m["id"], m["grid_ft"] or 5
        lit = {r["src"]: r["lit"] for r in db.execute("SELECT src, lit FROM vtt_lights WHERE map_id = ? AND src LIKE 'plan:%'", (mid,))}
        db.execute("DELETE FROM vtt_lights WHERE map_id = ? AND src LIKE 'plan:%'", (mid,))
        for q in f["lights"]:
            far = max(10, int(round(q["r"] * ft / 5)) * 5)
            src = f"plan:{q['i']}"
            near = max(5, far // 2 // 5 * 5)
            lid = K.add_light(mid, round(q["x"] * k, 1), round(q["y"] * k, 1), LAMP.get(q["c"].lower(), "Факел"), near, far - near, False, src)
            db.execute("UPDATE vtt_lights SET color = ?, lit = ? WHERE id = ?", (q["c"], lit.get(src, 1), lid))

    def put_rooms(m, f, k):
        db, mid = get_db(), m["id"]
        was = {p["plan"]: (jload(r["geom"]), p.get("seen")) for r in db.execute("SELECT geom, props FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", (mid,)) for p in [jload(r["props"])] if p.get("plan")}
        seen = {key for key, (_, on) in was.items() if on}
        db.execute("DELETE FROM vtt_shapes WHERE map_id = ? AND layer = 'room' AND json_extract(props, '$.plan') IS NOT NULL", (mid,))
        for q in f["rooms"]:
            try:
                s = clean_shape(shape_px(q["s"], k), m, MAX_OUTLINE)
            except (KeyError, TypeError, IndexError):
                s = None
            if s:
                if q["open"] and (q["k"] not in seen or was[q["k"]][0] != s):          # улица и двор вокруг дома: их видно сразу; очертания изменились — видно и новое
                    db.execute("INSERT INTO vtt_fog_ops (map_id, op, shape, draft, user_id, created_at) VALUES (?, 'show', ?, 0, ?, ?)", (mid, json.dumps(s), a.current_user()["id"], now()))
                shape_row(mid, "room", s, dict({"v": 1, "name": q["n"], "plan": q["k"]}, **({"seen": 1} if q["open"] or q["k"] in seen else {})), shape=s["t"])

    def put_zones(m, f, maps):
        """Местность: свои клетки плана меняются, закрашенные рукой остаются. Лестницы — «Переход», у каждой своё поле."""
        db, mid, rows = get_db(), m["id"], {}
        for r in db.execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'zone' AND shape = 'cells'", (mid,)):
            rows.setdefault(jload(r["props"]).get("kind"), r)
        ways = [{"c": [list(c) for c in q["c"]], "to": maps[q["to"]]} for q in f["stairs"] if q["to"] in maps and maps[q["to"]] != mid and q["c"]]
        want = dict(f["zones"], start=f["start"], portal=sorted({tuple(c) for w in ways for c in w["c"]}))
        for kind in set(want) | {k for k, r in rows.items() if jload(r["props"]).get("plan")}:
            new, r = [list(c) for c in want.get(kind) or []], rows.get(kind)
            props = jload(r["props"]) if r is not None else {"v": 1, "kind": kind}
            mine = {tuple(c) for c in props.get("plan") or []}
            hand = {tuple(c) for c in jload(r["geom"]).get("cells", [])} - mine if r is not None else set()
            all_ = sorted(hand | {tuple(c) for c in new})
            props["plan"] = new
            if kind == "portal":
                props["ways"] = ways
                if not props.get("to") and ways:
                    props["to"] = ways[0]["to"]
            if kind == "pit" and not props.get("depth"):
                props["depth"] = 30
            if not all_:
                if r is not None:
                    db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
            elif r is None:
                shape_row(mid, "zone", {"v": 1, "cells": all_}, props, vis="gm" if kind in ("portal", "pit") else "all")
            else:
                db.execute("UPDATE vtt_shapes SET geom = ?, props = ?, updated_at = ? WHERE id = ?", (json.dumps({"v": 1, "cells": all_}), json.dumps(props, ensure_ascii=False), now(), r["id"]))

    def stand(free, taken, k, near):
        """Место для существа в k клеток: ближайший к точке свободный квадрат из клеток комнаты → левая верхняя клетка или None."""
        have = set(free)
        for x, y in sorted(have, key=lambda c: (c[0] + k / 2 - near[0]) ** 2 + (c[1] + k / 2 - near[1]) ** 2):
            sq = [(x + i, y + j) for i in range(k) for j in range(k)]
            if all(c in have and c not in taken for c in sq):
                taken.update(sq)
                return x, y
        return None

    def put_foes(m, c, groups, free, near, px, taken):
        """Ставит существ одного места по клеткам комнаты. Номера и счёт фишек — как у обычного «Поставить». Возвращает, сколько встало."""
        db, n = get_db(), 0
        for ref, count, _ in groups:
            ids = K.add_tokens(m, c, [("mon", ref, count)], near[0] * px, near[1] * px) or []
            for tid in ids:
                size = G.SIZES.get(get_db().execute("SELECT size FROM vtt_tokens WHERE id = ?", (tid,)).fetchone()["size"], 1)
                k = max(1, int(size))
                at = stand(free, taken, k, near)
                if at:
                    get_db().execute("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", ((at[0] + k / 2) * px, (at[1] + k / 2) * px, tid))
                    n += 1
                else:
                    get_db().execute("DELETE FROM vtt_tokens WHERE id = ?", (tid,))
            op = db.execute("SELECT id FROM vtt_ops WHERE map_id = ? AND kind = 'add' ORDER BY id DESC LIMIT 1", (m["id"],)).fetchone()
            if ids and op:                       # «Повторить» вернёт их туда, где они встали
                db.execute("UPDATE vtt_ops SET after = ? WHERE id = ?", (json.dumps(K.token_rows(m["id"], ids), ensure_ascii=False), op["id"]))
        return n

    def settle(m, c, f, theme, seed, placed, want, levels, classes):
        """Враги, клад и ловушки на местах плана, где их ещё нет."""
        px, db = m["grid_px"], get_db()
        spots = [s for s in f["spots"] if s["i"] not in placed]
        taken = {tuple(G.cell_of(K.gdict(m), t["x"], t["y"])) for t in db.execute("SELECT x, y FROM vtt_tokens WHERE map_id = ?", (m["id"],))}
        done = {"foes": 0, "traps": 0, "caches": 0}
        if "foes" in want:
            who = PS.foes(theme, [dict(s, room=len(s["c"])) for s in spots if s["k"] in ("foe", "boss")], levels, seed)
            for s in spots:
                if s["i"] in who:
                    done["foes"] += put_foes(m, c, who[s["i"]], s["c"], (s["x"], s["y"]), px, taken)
        nums = a.campaign_rules(c["id"])["nums"]
        for s in spots:
            cell = [int(s["x"]), int(s["y"])]
            if s["k"] == "trap" and "traps" in want:
                chest = any(q["k"] == "cache" and abs(q["x"] - s["x"]) + abs(q["y"] - s["y"]) < 1.6 for q in f["spots"])
                shape_row(m["id"], "trap", {"v": 1, "cells": [list(q) for q in s["c"][:12]] or [cell]}, PS.trap(theme, s["v"], levels, nums, seed * 31 + s["i"], chest))
                done["traps"] += 1
            elif s["k"] == "cache" and "loot" in want:
                coins, items = PS.cache(s["v"], levels, classes, seed * 17 + s["i"])
                shape_row(m["id"], "cache", {"v": 1, "cells": [cell]}, {"v": 1, "name": "Сундук", "state": "closed", "stop": False, "dc": 0, "text": "", "locked": s["v"] == 3,
                                                                       "dc_pick": 15 if s["v"] == 3 else 0, "coins": coins, "items": items}, vis="all")
                done["caches"] += 1
        return done

    def fill(m, c, f, maps, plan, placed, want, levels, classes, n):
        """Всё, что даёт план этому полю. placed — где враги, клад и ловушки уже стоят. Возвращает итог в числах."""
        k = m["grid_px"]
        put_walls(m, f, k)
        put_lights(m, f, k)
        put_rooms(m, f, k)
        put_zones(m, f, maps)
        return settle(m, c, f, str(plan.get("theme") or "mix"), int(plan.get("seed") or 1) * 10 + n, placed, want, levels, classes)

    def read_form():
        raw = request.files.get("plan")
        p = read_plan(raw.read(MAX_DATA + 1) if raw else b"")
        try:
            fl = [read_floor(d) for d in json.loads(request.form.get("fields") or "[]")]
        except (ValueError, TypeError, AttributeError) as e:
            raise e if isinstance(e, BadPlan) else BadPlan("План не прочитался. Откройте его заново.")
        if len(fl) != len(p["floors"]) or any(f["W"] != q["W"] or f["H"] != q["H"] for f, q in zip(fl, p["floors"])):
            raise BadPlan("Этажи плана не сошлись. Откройте его заново.")
        title = " ".join((request.form.get("title") or "").split())[:70] or KINDS[p["kind"]]
        want = {w for w in ("foes", "loot", "traps") if request.form.get(w) == "1"}
        return p, fl, title, want

    def name_of(title, p, n):
        """Название поля этажа: у одноэтажного — просто название места."""
        if len(p["floors"]) == 1:
            return title
        return f"{title}: {str(p['floors'][n].get('name') or f'этаж {n + 1}').strip()[:30].lower()}"

    def build(cid, p, fl, title, want, house=""):
        """Новый план: поля всех этажей и всё, что на них стоит. → (номер плана, номера полей, итог)."""
        db, c = get_db(), a.get_campaign(cid)
        pics = [read_pic(n, f) for n, f in enumerate(fl)]
        if any(x is None for x in pics):
            raise BadPlan("Картинка этажа не дошла. Попробуйте ещё раз.")
        levels, classes, kept = read_party(cid)
        pid = db.execute("INSERT INTO map_plans (campaign_id, title, kind, data, house, updated_at, party) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (cid, title, p["kind"], pack(p), house, now(), kept)).lastrowid
        fog = "none" if p["kind"] == "road" else "manual"
        maps = {}
        for n, (f, (data, ext, px)) in enumerate(zip(fl, pics)):
            mid = maps[n] = K.save_field(cid, name_of(title, p, n), data, ext, aligned=True, grid_px=px, fog=fog)
            st = jload(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0])
            st.update(fog_rooms=1, light=f["light"] or "dark", grid_opacity=14)
            db.execute("UPDATE campaign_maps SET settings = ?, folder = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), title[:60] if len(fl) > 1 else "", mid))
            db.execute("INSERT INTO map_plan_floors (plan_id, n, map_id) VALUES (?, ?, ?)", (pid, n, mid))
        total = {"foes": 0, "traps": 0, "caches": 0}
        for n, f in enumerate(fl):
            m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (maps[n],)).fetchone()
            got = fill(m, c, f, maps, p, set(), want, levels, classes, n)
            total = {k: total[k] + got[k] for k in total}
            db.execute("UPDATE map_plan_floors SET placed = ? WHERE map_id = ?", (json.dumps([s["i"] for s in f["spots"]]), m["id"]))
            db.execute("UPDATE vtt_ops SET undone = 2 WHERE map_id = ?", (m["id"],))          # расстановка — начало поля, а не шаг, который можно отменить
            K.write_op(m, "field", [], label="Поле построено по плану")
        return pid, maps, total

    K.plan_build = build

    def rebuild(p0, p, fl, title, want):
        """План поправили: свои стены, свет, комнаты и местность — заново, остальное на поле не трогаем.
        Новые враги, ловушки и клад встают, только когда Мастер закончил правку (settle): до этого он ещё двигает их на плане."""
        ready = request.form.get("settle") == "1"
        db, cid, pid = get_db(), p0["campaign_id"], p0["id"]
        c, (*levels, kept) = a.get_campaign(cid), read_party(cid, p0["party"])          # новые враги — под тот же отряд, что и первые
        have, old, maps = floors_of(pid), unpack(p0["data"]), {}
        fog, trash = "none" if p["kind"] == "road" else "manual", []
        pics = {n: read_pic(n, f) for n, f in enumerate(fl)}
        for n, f in enumerate(fl):
            if n in have:
                maps[n] = have[n]["map_id"]
            elif pics[n]:
                data, ext, px = pics.pop(n)
                maps[n] = K.save_field(cid, name_of(title, p, n), data, ext, aligned=True, grid_px=px, fog=fog)
                st = jload(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (maps[n],)).fetchone()[0])
                st.update(fog_rooms=1, light=f["light"] or "dark", grid_opacity=14)
                db.execute("UPDATE campaign_maps SET settings = ?, folder = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), title[:60] if len(fl) > 1 else "", maps[n]))
                db.execute("INSERT INTO map_plan_floors (plan_id, n, map_id) VALUES (?, ?, ?)", (pid, n, maps[n]))
        for n, r in have.items():
            if n >= len(fl):                     # этаж убрали из плана: поле остаётся Мастеру, но больше с планом не связано
                db.execute("DELETE FROM map_plan_floors WHERE plan_id = ? AND n = ?", (pid, n))
        total = {"foes": 0, "traps": 0, "caches": 0}
        for n, f in enumerate(fl):
            if n not in maps:
                continue
            m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (maps[n],)).fetchone()
            if pics.get(n):
                k0 = m["grid_px"]
                trash.append(swap_pic(m, pics[n]))
                k = pics[n][2]
                if abs(k - k0) > .01:            # этаж стал больше, картинка мельче: всё, что стоит на поле, — туда же, в те же клетки
                    for table, cols in (("vtt_tokens", "x y"), ("vtt_lights", "x y"), ("vtt_walls", "x1 y1 x2 y2")):
                        db.execute(f"UPDATE {table} SET {', '.join(f'{q} = {q} * ?' for q in cols.split())} WHERE map_id = ?", (*[k / k0] * len(cols.split()), m["id"]))
                    db.execute("UPDATE campaign_maps SET grid_px = ?, grid_px_y = NULL, grid_ox = 0, grid_oy = 0 WHERE id = ?", (k, m["id"]))
                m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()
            if m["title"] == name_of(p0["title"], old, n) if n < len(old["floors"]) else True:          # своё название поля Мастер мог поменять — его не трогаем
                db.execute("UPDATE campaign_maps SET title = ? WHERE id = ?", (name_of(title, p, n), m["id"]))
            placed = set(json.loads(have[n]["placed"])) if n in have else set()
            got = fill(m, c, f, maps, p, placed, want if ready else set(), *levels, n)
            total = {k: total[k] + got[k] for k in total}
            db.execute("UPDATE map_plan_floors SET placed = ? WHERE map_id = ?", (json.dumps(sorted(placed | ({s["i"] for s in f["spots"]} if ready else set()))), m["id"]))
            rev = K.write_op(m, "field", [], label="План изменён")
            db.execute("UPDATE vtt_ops SET undone = 2 WHERE map_id = ? AND id > ?", (m["id"], m["rev"]))
            for table in ("vtt_walls", "vtt_shapes", "vtt_lights", "vtt_tokens"):          # клиенты перечитывают разметку по ревизии
                db.execute(f"UPDATE {table} SET rev = ? WHERE map_id = ?", (rev, m["id"]))
            st = jload(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()[0])
            if f["light"] and n < len(old["floors"]) and f["light"] != old["floors"][n].get("light"):          # время суток сменили в плане
                st["light"] = f["light"]
            st["ops_floor"] = rev                # у всех, кто смотрит поле, — полное состояние вместо дельты
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), m["id"]))
            K.fog_bump(m, True)
        db.execute("UPDATE map_plans SET title = ?, kind = ?, data = ?, rev = rev + 1, updated_at = ?, party = ? WHERE id = ?", (title, p["kind"], pack(p), now(), kept, pid))
        return maps, total, trash

    # ---------- страницы ----------
    def towns_of(cid):
        """Нарисованные города кампании: под их улицами строятся ходы, вывески домов достаются подвалам."""
        db = get_db()
        names = {}
        for r in db.execute("SELECT p.map_id, p.spot, p.title FROM map_places p JOIN map_towns t ON t.map_id = p.map_id JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ? AND p.spot IS NOT NULL AND p.title != ''", (cid,)):
            names.setdefault(r["map_id"], {})[r["spot"]] = r["title"]
        return [{"id": r["id"], "title": r["title"], "data": url_for("town_data", mid=r["id"]), "names": names.get(r["id"], {})}
                for r in db.execute("SELECT m.id, m.title FROM map_towns t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? ORDER BY m.title", (cid,))]

    def editor(c, p=None, n=0, **extra):
        levels = party_for(c["id"], p["party"] if p else "")[0] if party(c["id"])[0] or (p and p["party"]) else []          # у плана со своим отрядом — его числа
        cfg = {"csrf": a.csrf_token(), "pid": p["id"] if p else None, "title": p["title"] if p else "", "rev": p["rev"] if p else 0, "floor": n,
               "create": url_for("plan_create", cid=c["id"]), "back": url_for("campaign_map", cid=c["id"], tab="fields"), "kind": request.args.get("kind") if request.args.get("kind") in KINDS else "dungeon",
               "o": {k: request.args[k] for k in ("theme", "season", "time", "town") if k in request.args}, "towns": towns_of(c["id"]), "way": request.args.get("way", 0, type=int), "files": FILES, "party": {"n": len(levels) or 4, "level": round(sum(levels) / len(levels)) if levels else 1, "own": int(bool(levels))}, **extra}
        if p:
            cfg.update(data=url_for("plan_data", pid=p["id"]), save=url_for("plan_save", pid=p["id"]), fields={r["n"]: url_for("campaign_map", cid=c["id"], f=r["map_id"]) for r in floors_of(p["id"]).values()})
            cfg["back"] = cfg["fields"].get(n) or cfg["back"]
            cfg["placed"] = {r["n"]: json.loads(r["placed"]) for r in floors_of(p["id"]).values()}
            mid, _, rest = p["house"].partition(":")
            s = site(int(mid), int(rest.rsplit(":", 1)[-1])) if mid.isdigit() and rest != "under" else None
            if s and s["key"] == p["house"]:         # дом ещё стоит в городе: «Построить другое» снова возьмёт его контур
                cfg["site"] = s
        return render_template("plan_editor.html", c=c, p=p, cfg=cfg)

    a.plan_editor = editor

    @app.route("/campaign/<int:cid>/plan/new")
    @a.admin_required
    def plan_new(cid):
        return editor(a.get_campaign(cid))

    @app.route("/campaign/<int:cid>/plan", methods=["POST"])
    @a.admin_required
    def plan_create(cid):
        c = a.get_campaign(cid)
        p, fl, title, want = read_form()
        mid, _, spot = (request.form.get("house") or "").partition(":")
        s = site(int(mid), int(spot)) if mid.isdigit() and spot.isdigit() else None
        under = f"{int(mid)}:under" if mid.isdigit() and spot == "under" and (town_of(int(mid))[0] or {"campaign_id": 0})["campaign_id"] == cid else ""
        if at_house(cid, under):                 # первые ходы запомнены за городом, следующие — просто ещё одно место
            under = ""
        if s and (s["cid"] != cid or at_house(cid, s["key"])):
            raise BadPlan("План этого дома уже есть. Откройте его кнопкой «Изнутри» на карте города.")
        pid, maps, total = build(cid, p, fl, title, want, s["key"] if s else under)
        if request.form.get("way", type=int):         # встреча в пути: отряд сразу на этом поле
            a.journey_built(c, request.form.get("way", type=int), maps[0], fl[0]["start"][0] if fl[0]["start"] else (2, fl[0]["H"] // 2))
        if request.form.get("place", type=int):       # место на карте мира: теперь в него входят с карты (turntables/map_dive.py)
            a.dive_keep(cid, request.form.get("place", type=int), f"field:{maps[0]}")
        a.bump(cid)
        get_db().commit()
        return {"ok": True, "pid": pid, "rev": 1, "total": total, "url": url_for("campaign_map", cid=cid, f=maps[0]), "edit": url_for("plan_draw", pid=pid)}

    @app.route("/plan/<int:pid>")
    @a.admin_required
    def plan_draw(pid):
        p = need(pid)
        return editor(a.get_campaign(p["campaign_id"]), p, max(0, request.args.get("n", 0, type=int)))

    @app.route("/plan/<int:pid>.json")
    @a.admin_required
    def plan_data(pid):
        """План для браузера Мастера. ?file=1 — файл на компьютер."""
        p = need(pid)
        d = unpack(p["data"])
        d["title"] = p["title"]
        resp = make_response(pack(d))
        resp.headers["Cache-Control"] = "private, no-store"
        resp.headers["X-Plan-Rev"] = str(p["rev"])
        if request.args.get("file"):
            resp.mimetype = "application/octet-stream"
            resp.headers.set("Content-Disposition", "attachment", filename=(re.sub(r'[\\/:*?"<>|]+', " ", p["title"]).strip() or "План") + ".plan")
        else:
            resp.mimetype = "application/json"
            resp.headers["Content-Encoding"] = "gzip"
        return resp

    @app.route("/plan/<int:pid>", methods=["POST"])
    @a.admin_required
    def plan_save(pid):
        p0 = need(pid)
        p, fl, title, want = read_form()
        if request.form.get("rev", type=int) != p0["rev"]:
            return {"ok": False, "error": "Этот план уже изменили в другом окне.", "conflict": True}, 409
        maps, total, trash = rebuild(p0, p, fl, title, want)
        a.bump(p0["campaign_id"])
        get_db().commit()
        for name in trash:
            drop_pic(name)
        cid = p0["campaign_id"]
        return {"ok": True, "pid": pid, "rev": p0["rev"] + 1, "total": total, "fields": {n: url_for("campaign_map", cid=cid, f=mid) for n, mid in maps.items()}}

    @app.errorhandler(BadPlan)
    def bad_plan(e):
        return {"ok": False, "error": str(e)}, 400

    # ---------- дома города ----------
    def town_of(mid):
        """Карта города и он сам: (строка карты, данные). Не город — (None, {})."""
        from .town_map import unpack as open_town
        t = get_db().execute("SELECT m.*, t.data FROM map_towns t JOIN campaign_maps m ON m.id = t.map_id WHERE t.map_id = ?", (mid,)).fetchone()
        return (t, open_town(t["data"])) if t else (None, {})

    def site(mid, spot):
        """Дом на карте города для окна «Что построить»: откуда взять контур и как место называется."""
        m, d = town_of(mid)
        b = next((q for q in d.get("b") or [] if q.get("i") == spot), None)
        if b is None:
            return None
        r = get_db().execute("SELECT title FROM map_places WHERE map_id = ? AND spot = ?", (mid, spot)).fetchone()
        return {"key": house_key(mid, d, spot), "cid": m["campaign_id"], "spot": spot, "town": url_for("town_data", mid=mid), "title": r["title"] if r else "", "back": url_for("campaign_map", cid=m["campaign_id"], m=mid)}

    def home(p):
        """Город, в котором стоит дом этого плана: название и ссылка на карту."""
        mid = p["house"].split(":")[0]
        r = get_db().execute("SELECT id, title FROM campaign_maps WHERE id = ?", (int(mid),)).fetchone() if mid.isdigit() else None
        return {"title": r["title"], "url": url_for("campaign_map", cid=p["campaign_id"], m=r["id"])} if r else None

    def at_house(cid, key):
        return get_db().execute("SELECT id FROM map_plans WHERE campaign_id = ? AND house = ? ORDER BY id DESC", (cid, key)).fetchone() if key else None

    @app.route("/map/<int:mid>/inside/<int:spot>")
    @a.admin_required
    def plan_inside(mid, spot):
        """«Изнутри» у дома на карте города: готовый план открывается полем, у нового — окно с вариантами."""
        m, s = a.get_map(mid), site(mid, spot)
        if s is None:
            a.flash("Этого дома на карте уже нет.", "warn")
            return redirect(url_for("campaign_map", cid=m["campaign_id"], m=mid))
        had = at_house(s["cid"], s["key"])
        return redirect(url_for("plan_open", pid=had["id"])) if had else editor(a.get_campaign(s["cid"]), site=s, kind="house", back=s["back"], title=s["title"])

    @app.route("/map/<int:mid>/under")
    @a.admin_required
    def plan_under(mid):
        """«Ходы под городом» у карты города: готовые открываются полем, иначе — окно, где этот город уже выбран."""
        m = a.get_map(mid)
        if town_of(mid)[0] is None:
            return redirect(url_for("campaign_map", cid=m["campaign_id"], m=mid))
        had = at_house(m["campaign_id"], f"{mid}:under")
        return redirect(url_for("plan_open", pid=had["id"])) if had else editor(a.get_campaign(m["campaign_id"]), kind="sewer", o={"town": str(mid)}, back=url_for("campaign_map", cid=m["campaign_id"], m=mid))

    # ---------- на поле: этажи и бродячие чудовища ----------
    def way_up(m):
        """Поле — место на карте мира: куда из него выйти. Этажи одного плана выходят в одно место."""
        got = plan_of(m["id"])
        return a.up_from("field", [r["map_id"] for r in floors_of(got[0]["id"]).values()] if got else [m["id"]], m["campaign_id"])

    K.way_up = way_up

    def bar(m):
        """Что показать Мастеру на поле, сделанном по плану: правка, этажи, бросок бродячих чудовищ."""
        got = plan_of(m["id"])
        if not got:
            return None
        p, n = got
        names = [str(f.get("name") or f"Этаж {i + 1}") for i, f in enumerate(unpack(p["data"])["floors"])]
        fl = floors_of(p["id"])
        return {"id": p["id"], "title": p["title"], "edit": url_for("plan_draw", pid=p["id"], n=n), "n": n, "roam": url_for("plan_roam", mid=m["id"]) if p["kind"] in ROAM else "", "dc": ROAM_DC, "home": home(p) or way_up(m),
                "floors": [{"n": i, "name": names[i] if i < len(names) else f"Этаж {i + 1}", "url": url_for("campaign_map", cid=p["campaign_id"], f=r["map_id"])} for i, r in fl.items()] if len(fl) > 1 else []}

    K.plan_bar = bar

    def walk(f):
        """Где бродят чудовища: ходы и пещеры плана, без провалов, глубины, лестниц и крупной обстановки."""
        def pairs(c):
            return {(int(c[i]), int(c[i + 1])) for i in range(0, len(c or []) - 1, 2)}
        areas = [q for q in f.get("areas") or [] if (q.get("s") or {}).get("t") == "cells"]
        out = set().union(*(pairs(q["s"]["c"]) for q in areas if q.get("k") != "room")) or set().union(*(pairs(q["s"]["c"]) for q in areas))
        z = f.get("zones") or {}
        out -= pairs(f.get("cut")) | pairs(z.get("pit")) | pairs(z.get("deep"))
        out -= {(q["x"] + i, q["y"] + j) for q in f.get("stairs") or [] for i in range(q.get("w", 2)) for j in range(q.get("h", 2))}
        out -= {(int(q["x"]), int(q["y"])) for q in f.get("things") or [] if q.get("k") not in SOFT and "x" in q}
        return sorted(out)

    @app.route("/map/<int:mid>/roam", methods=["POST"])
    @a.admin_required
    def plan_roam(mid):
        """Бродячие чудовища: к20, при 18 и выше по ходу кто-то идёт. force=1 — поставить без броска."""
        m, c = K.gm_field(mid)
        got = plan_of(mid)
        if not got or got[0]["kind"] not in ROAM:
            return K.fail("Бродячие чудовища ходят только в подземельях и пещерах.", 409, "noplan")
        d, n = unpack(got[0]["data"]), got[1]
        roll = None if request.form.get("force") == "1" else random.randint(1, 20)
        if roll is not None and roll < ROAM_DC:
            K.write_op(m, "note", [], label=f"Бродячие чудовища: на к20 выпало {roll}, тихо")
            return K.done(m, c, request.form.get("since", type=int), roll=roll, came="")
        levels, _ = party_for(m["campaign_id"], got[0]["party"])
        who = PS.wander(str(d.get("theme") or "mix"), levels)
        if not who:
            return K.fail("Не нашлось подходящих существ.", 409, "none")
        px, db = m["grid_px"], get_db()
        way = walk(d["floors"][n]) if n < len(d["floors"]) else []
        gd = K.gdict(m)
        toks = db.execute("SELECT x, y, actor, size FROM vtt_tokens WHERE map_id = ?", (mid,)).fetchall()
        taken = {tuple(G.cell_of(gd, t["x"], t["y"])) for t in toks}
        heroes = [G.cell_of(gd, t["x"], t["y"]) for t in toks if t["actor"].startswith("pc:")]
        dark = [q for q in way if K.fog_mode(m) == "none" or K.fog_closed_at(m, (q[0] + .5) * px, (q[1] + .5) * px)] or way

        def far(q):
            return min((max(abs(q[0] - h[0]), abs(q[1] - h[1])) for h in heroes), default=99)
        spots = [q for q in dark if far(q) >= 6] or dark
        if not spots:
            return K.fail("Для бродячих чудовищ не нашлось места: на плане нет ходов.", 409, "noway")
        spots.sort(key=far)
        floor, last = set(way), db.execute("SELECT COALESCE(MAX(id), 0) FROM vtt_ops WHERE map_id = ?", (mid,)).fetchone()[0]
        for turn in range(12):                   # крупному зверю узкий ход не по росту: другое место, потом другой зверь
            at = random.choice(spots[:max(6, len(spots) // 3)])          # поближе к героям, но дальше шести клеток и под туманом
            near = [(at[0] + i, at[1] + j) for i in range(-4, 5) for j in range(-4, 5)]
            n = put_foes(m, c, [who], [q for q in near if q in floor], (at[0] + .5, at[1] + .5), px, taken)
            if n:
                break
            db.execute("DELETE FROM vtt_ops WHERE map_id = ? AND id > ?", (mid, last))
            if turn % 3 == 2:
                who = PS.wander(str(d.get("theme") or "mix"), levels or [1] * 4) or who
        if not n:
            return K.fail("Для бродячих чудовищ не нашлось места.", 409, "noway")
        text = who[2] + (f" × {n}" if n > 1 else "")
        K.write_op(m, "note", [], label="Бродячие чудовища: " + (f"на к20 выпало {roll}, " if roll else "") + text)
        a.bump(m["campaign_id"])
        return K.done(m, c, None, roll=roll, came=text, at=[(at[0] + .5) * px, (at[1] + .5) * px])

    # ---------- уборка ----------
    def orphans(cid):
        """Поля всех этажей удалены — план больше не нужен."""
        get_db().execute("DELETE FROM map_plans WHERE campaign_id = ? AND id NOT IN (SELECT plan_id FROM map_plan_floors)", (cid,))

    a.plan_orphans = K.plan_orphans = orphans

    @app.route("/plan/<int:pid>/open")
    @a.admin_required
    def plan_open(pid):
        """Первый этаж плана как поле; полей не осталось — в редактор."""
        p, fl = need(pid), floors_of(pid)
        first = next(iter(fl.values()), None)
        return redirect(url_for("campaign_map", cid=p["campaign_id"], f=first["map_id"]) if first else url_for("plan_draw", pid=pid))
