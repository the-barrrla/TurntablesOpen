"""Поле, фаза 6: шаблоны областей и цели.

Область — фигура заклинания на поле (сфера, конус, куб, линия, цилиндр) в vtt_shapes, слой aoe. Сервер считает задетые
клетки (правило кампании: половина клетки, любая часть или центр; turntables/vtt_geom.py) и не пускает область за
преграды с галочкой «область не проходит» — либо по прямой от точки начала, либо, для «огибает углы», растеканием по
клеткам. Шаблон видят все; список задетых Мастер получает полным (со спрятанными), игрок — только видимых.
У области может быть заклинание (props.sp): форма, размер, цвет и урон — из таблицы чисел (turntables/spell_numbers.py), а
длящееся заклинание само остаётся зоной и гаснет вместе с концентрацией заклинателя.
Область может ездить с фишкой (props.at, 3.6): «Духовные стражи», «Аура живучести» и любая, которую Мастер привязал.
Место такой области — всегда место фишки: follow() сверяет их при каждом чтении поля, поэтому ход, отмена хода, удар
вслед и переход на другое поле работают сами. Герой и союзник, сосредоточенные на таком заклинании, получают круг сразу.
Игрок область предлагает, применяет Мастер: «Открыть действие» ведёт в существующую форму «⚡ Действие» с отмеченными
целями. Область можно оставить зоной: вошедшая в неё фишка даёт Мастеру подсказку.

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import math
import re

from flask import abort, g, request, url_for

from . import dnd_data as D
from . import vtt_geom as G

SHAPES = {"sphere": "Сфера", "cone": "Конус", "cube": "Куб", "line": "Линия", "cylinder": "Цилиндр"}
RULES = {"half": "Половина клетки (Руководство Мастера)", "any": "Любая часть клетки (Занатар)", "center": "Центр клетки"}
COLORS = ("fire", "cold", "acid", "lightning", "poison", "necrotic", "radiant", "force", "thunder", "psychic")
MAX_AOE, MAX_FT = 40, 500
WIDE = {"gust-of-wind": 10, "tidal-wave": 10, "tsunami": 50}          # ширина линии, если не 5 футов
ROUND = ("sphere", "cylinder")
STILL = {"tiny-hut", "globe-of-invulnerability", "investiture-of-stone"}      # вокруг заклинателя, но с ним не ездят
RIDE = {"gust-of-wind"}                                                       # не круг, но исходит от заклинателя всё время
FAR = {"melfs-minute-meteors", "investiture-of-wind"}                         # «на себя», а область — в точке поодаль


def clean_shape(f, m, old=None):
    """Фигура области из формы поверх прежней: вид, точка начала (пиксели), размер и ширина в футах, угол в градусах."""
    s = dict(old or {"t": "sphere", "size": 20, "w": 5, "a": 0})
    if f.get("t") in SHAPES:
        s["t"] = f.get("t")
    for key in ("x", "y"):
        if f.get(key) is not None:
            v = f.get(key, type=float)
            if v is None or not math.isfinite(v):
                return None
            s[key] = round(max(-m["w"], min(2 * (m["w"] if key == "x" else m["h"]), v)), 1)
    if "x" not in s or "y" not in s:
        return None
    if f.get("size") is not None:
        v = f.get("size", type=int)
        s["size"] = max(5, min(MAX_FT, v or 5))
    if f.get("w") is not None:
        s["w"] = max(5, min(60, f.get("w", type=int) or 5))
    if f.get("z") is not None:          # высота точки начала над землёй
        s["z"] = max(-500, min(1000, 5 * round((f.get("z", type=int) or 0) / 5)))
        if not s["z"]:
            s.pop("z")
    if f.get("a") is not None:
        v = f.get("a", type=float)
        s["a"] = round(v % 360, 1) if v is not None and math.isfinite(v) else 0
    return s


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    def spell_of(sid):
        """Заклинание с областью для поля: фигура, размер, цвет, концентрация, срок в раундах, строка чисел. Без области — None."""
        sp, n = D.SPELLS_BY_ID.get(sid) or {}, (a.spell_numbers(sid) or {}).get("data") or {}
        if not sp or n.get("shape") not in SHAPES or not n.get("ft"):
            return None
        me, lasts = (sp.get("range") or "").startswith("На себя") and sid not in FAR, not sp["duration"].startswith("Мгновенная")
        line = a.app.jinja_env.globals["spell_nums_line"]({k: v for k, v in n.items() if k not in ("up", "shape", "ft")}, sp["level"])
        return {"id": sid, "name": sp["name"], "level": sp["level"], "t": n["shape"], "size": n["ft"], "w": WIDE.get(sid, 5),
                "color": n["dt"] if n.get("dt") in COLORS else "force", "conc": bool(sp.get("concentration")), "note": n.get("note") or "",
                "rounds": D.concentration_rounds(sp["duration"]) or 0, "lasts": lasts, "me": me,
                "ride": sid in RIDE or me and lasts and n["shape"] in ROUND and sid not in STILL, "line": line.replace(" | ", " · ")}

    def zone_of(sp):
        """Зона длящегося заклинания: что в ней происходит и гаснет ли она с концентрацией."""
        return {"text": " · ".join(x for x in (sp["line"], sp["note"]) if x)[:200], "conc": sp["conc"],
                **({"rounds": sp["rounds"]} if not sp["conc"] and 0 < sp["rounds"] <= 100 else {})}          # срок считает turntables/vtt_zones.py

    def caster(m, c, role, uid, want=""):
        """Кто накладывает: у игрока — его герой, у Мастера — указанный участник."""
        if role != "gm":
            ch = get_db().execute("SELECT id FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' ORDER BY id", (c["id"], uid)).fetchone()
            return f"pc:{ch['id']}" if ch else ""
        return want if want.split(":")[0] in ("pc", "npc", "en") and a.can_act_key(want, c) else ""

    def rows(mid):
        cache = g.setdefault("_vtt_aoe", {})
        if mid not in cache:
            cache[mid] = [dict(r) for r in get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'aoe' ORDER BY id", (mid,))]
        return cache[mid]

    def forget(mid):
        (g.get("_vtt_aoe") or {}).pop(mid, None)

    # ---------------- область ездит с фишкой ----------------
    def carrier(m, p):
        """Фишка, с которой ездит область: та самая, а если её поставили заново — фишка того же участника. None — на этом поле её нет."""
        if not p.get("at"):
            return None
        db = get_db()
        t = db.execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (p["at"], m["id"])).fetchone()
        return t or (db.execute("SELECT * FROM vtt_tokens WHERE actor = ? AND map_id = ?", (p["at_key"], m["id"])).fetchone() if p.get("at_key") else None)

    def seat(m, s, p, t):
        """Ставит фигуру на фишку: круг — вокруг её пространства, остальное — на том же расстоянии от её центра."""
        dx, dy = (0, 0) if s["t"] in ROUND else p.get("off") or (0, 0)
        s.update(x=round(t["x"] + dx, 1), y=round(t["y"] + dy, 1))
        if s["t"] in ROUND:
            s["pad"] = (t["w"] or K.sizes.get(t["size"], 1)) * (m["grid_ft"] or 5) / 2
            s.pop("z", None)                 # высота — у самой фишки
        else:
            s.pop("pad", None)

    def tie(m, s, p, t):
        """Привязывает область к фишке."""
        p.update(at=t["id"], at_key=t["actor"] if t["actor"].split(":")[0] in ("pc", "npc", "en") else "", off=[round(s["x"] - t["x"], 1), round(s["y"] - t["y"], 1)])
        seat(m, s, p, t)

    def untie(s, p):
        for k in ("at", "at_key", "off"):
            p.pop(k, None)
        s.pop("pad", None)

    def store(m, sid, s, p):
        p["cells"] = [list(x) for x in cells_for(m, s, p.get("rule") or "half", p.get("wrap"))]
        get_db().execute("UPDATE vtt_shapes SET map_id = ?, shape = ?, geom = ?, props = ?, updated_at = ? WHERE id = ?",
                         (m["id"], s["t"], json.dumps(s), json.dumps(p, ensure_ascii=False), now(), sid))

    def follow(m):
        """Области, которые ездят с фишками, — на место своих фишек. True — что-то сдвинулось."""
        moved, db = False, get_db()
        for r in db.execute("SELECT s.* FROM vtt_shapes s JOIN campaign_maps mm ON mm.id = s.map_id WHERE mm.campaign_id = ? AND s.layer = 'aoe'"
                            " AND s.props LIKE '%\"at\":%'", (m["campaign_id"],)).fetchall():
            p, s = jload(r["props"]), jload(r["geom"])
            t = carrier(m, p)
            if t is None:          # фишки нет ни здесь, ни на других полях кампании — области ездить не с кем
                if r["map_id"] == m["id"] and not db.execute("SELECT 1 FROM vtt_tokens t JOIN campaign_maps mm ON mm.id = t.map_id WHERE mm.campaign_id = ? AND (t.id = ? OR t.actor = ? AND t.actor != '')",
                                                             (m["campaign_id"], p["at"], p.get("at_key") or "")).fetchone():
                    db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
                    moved = True
                continue
            was = dict(s)
            seat(m, s, p, t)
            if s != was or r["map_id"] != m["id"] or p["at"] != t["id"]:
                p["at"] = t["id"]
                store(m, r["id"], s, p)
                moved = True
        if moved:
            forget(m["id"])
        return moved

    def same(m, actor, sid):
        """Области того же заклинания у того же заклинателя."""
        return [r for r in rows(m["id"]) if (jload(r["props"]).get("actor"), jload(r["props"]).get("sp")) == (actor, sid)]

    def riders(m, ids):
        """Фишки убирают с поля — их области уходят вместе с ними; отмена вернёт и то и другое: {ключ: строка} для записи об операции."""
        out = {}
        for r in rows(m["id"]):
            if jload(r["props"]).get("at") in ids:
                out[f"s{r['id']}"] = dict(r)
                get_db().execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
        forget(m["id"])
        return out

    K.aoe_riders = riders

    def by_name(name):
        """Заклинание, круг которого ездит с заклинателем, по названию из трекера концентрации."""
        if name not in _named:
            sid = next((i for i, sp in D.SPELLS_BY_ID.items() if sp["name"].lower() == name.lower()), None)
            _named[name] = spell_of(sid) if sid else None
        return _named[name] if _named[name] and _named[name]["ride"] and _named[name]["t"] in ROUND else None

    _named = {}

    def surround(m, c, info):
        """Герой или союзник сосредоточился на «Духовных стражах» — круг появляется вокруг его фишки сам. Убрал Мастер — до конца этой
        концентрации не вернётся (props.off_by). Врагов не касается: «Преграда магии» невидима, решает Мастер."""
        made, db = False, get_db()
        have = {(jload(r["props"]).get("actor"), jload(r["props"]).get("sp")) for r in rows(m["id"])}
        for t in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND (actor LIKE 'pc:%' OR side = 'ally' AND (actor LIKE 'npc:%' OR actor LIKE 'en:%'))", (m["id"],)).fetchall():
            live = (info.get(t["actor"]) or {}).get("live") or {}
            sp = by_name(live["conc"]) if live.get("conc") and not live.get("dead") else None
            if sp is None or (t["actor"], sp["id"]) in have:
                continue
            s = {"t": sp["t"], "size": sp["size"], "w": sp["w"], "a": 0, "x": t["x"], "y": t["y"]}
            p = {"v": 1, "name": sp["name"], "color": sp["color"], "wrap": False, "rule": rule_of(c), "sp": sp["id"], "actor": t["actor"], "who": "",
                 "zone": dict(zone_of(sp), seen=1), "auto": 1}
            tie(m, s, p, t)
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, owner_id, created_at, updated_at) VALUES (?, 'aoe', ?, ?, '{}', 'all', NULL, ?, ?)",
                             (m["id"], s["t"], json.dumps(s), now(), now())).lastrowid
            store(m, sid, s, p)
            made = True
        if made:
            forget(m["id"])
        return made

    def rule_of(c):
        r = K.vtt_rules(c).get("aoe_rule")
        return r if r in RULES else "half"

    def stops(m):
        """Преграды, которые не пропускают область: галочка «область не проходит», кроме открытых дверей."""
        return [(w["x1"], w["y1"], w["x2"], w["y2"]) for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ?", (m["id"],))
                if w["flags"] & 8 and not (w["kind"] in ("door", "secret") and w["door"] in ("open", "broken"))]

    def clear_to(x0, y0, x, y, walls):
        ln = math.hypot(x - x0, y - y0)
        if ln < 1.6:
            return True
        ux, uy = (x - x0) / ln, (y - y0) / ln
        ax, ay, bx, by = x0 + ux * .75, y0 + uy * .75, x - ux * .75, y - uy * .75
        return not any(G.seg_hit(ax, ay, bx, by, *w) for w in walls)

    def cells_for(m, s, rule, wrap):
        """Задетые клетки с учётом преград. wrap — «огибает углы»: область растекается по клеткам в обход преград."""
        gd = K.gdict(m)
        if gd["type"] != "square":
            return []
        cells = G.aoe_cells(gd, s, rule)
        walls = stops(m)
        if not walls or not cells:
            return cells
        px, py = gd["px"], gd.get("py") or gd["px"]

        def reached(c):
            cx, cy = G.cell_center(gd, c)
            pts = [(cx, cy)] + [(cx + dx * px * .42, cy + dy * py * .42) for dx in (-1, 1) for dy in (-1, 1)]
            return any(clear_to(s["x"], s["y"], x, y, walls) for x, y in pts)
        direct = [c for c in cells if reached(c)]
        if not wrap:
            return direct
        inside, seen = set(cells), set()
        near = sorted(direct, key=lambda c: (G.cell_center(gd, c)[0] - s["x"]) ** 2 + (G.cell_center(gd, c)[1] - s["y"]) ** 2)
        if not near:
            return []
        d0 = (G.cell_center(gd, near[0])[0] - s["x"]) ** 2 + (G.cell_center(gd, near[0])[1] - s["y"]) ** 2
        queue = [c for c in near if (G.cell_center(gd, c)[0] - s["x"]) ** 2 + (G.cell_center(gd, c)[1] - s["y"]) ** 2 <= d0 + 1]
        seen.update(queue)
        while queue:
            cur = queue.pop()
            for nb in G.neighbors(gd, cur):
                if nb in inside and nb not in seen and G.step_wall(gd, cur, nb, walls) < 0:
                    seen.add(nb)
                    queue.append(nb)
        return [c for c in cells if c in seen]

    def under(m, s, tid, p):
        """Фишка, к которой привязать область: выделенная, иначе та, на которой область стоит, иначе фишка заклинателя."""
        db = get_db()
        t = db.execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (tid, m["id"])).fetchone() if tid else None
        if t is None:
            near = sorted((math.hypot(q["x"] - s["x"], q["y"] - s["y"]) / (q["w"] or K.sizes.get(q["size"], 1)), q["id"])
                          for q in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor NOT LIKE 'obj:%'", (m["id"],)))
            if near and near[0][0] <= m["grid_px"] * .75:
                t = db.execute("SELECT * FROM vtt_tokens WHERE id = ?", (near[0][1],)).fetchone()
        if t is None and p.get("actor"):
            t = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], p["actor"])).fetchone()
        return t

    def skey(sid):
        r = get_db().execute("SELECT * FROM vtt_shapes WHERE id = ?", (sid,)).fetchone()
        return {f"s{sid}": dict(r) if r else None}

    def side_of(m, actor):
        t = get_db().execute("SELECT side FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], actor)).fetchone() if actor else None
        return t["side"] if t else ""

    # ---------------- высота (turntables/vtt_high.py) ----------------
    def span(m, t):
        return t["elev"], t["elev"] + max(1, G.SIZES.get(t["size"], 1)) * (m["grid_ft"] or 5)

    def tall(p):
        """Высота цилиндра: из описания заклинания, у нарисованного — 40 футов."""
        n = re.search(r"высот\w+\s+(?:в\s+|до\s+)?(\d+)|(\d+)[- ]фут\w*\s+(?:в\s+)?высот", (D.SPELLS_BY_ID.get(p.get("sp")) or {}).get("desc") or "")
        return int(n.group(1) or n.group(2)) if n else 40

    def base(m, s, p):
        """Откуда область по высоте: от фишки, с которой ездит; конус и линия — от заклинателя, что стоит в их начале; иначе — точка s.z."""
        t = carrier(m, p)
        if t is None and not s.get("z") and s["t"] in ("cone", "line") and p.get("actor"):
            t = get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], p["actor"])).fetchone()
            if t is not None and max(abs(t["x"] - s["x"]), abs(t["y"] - s["y"])) > (K.sizes.get(t["size"], 1) / 2 + .6) * m["grid_px"]:
                t = None
        return span(m, t) if t is not None else (s.get("z") or 0,) * 2

    def slice_at(m, s, p, t, b=None):
        """Фигура области на высоте фишки: сама область, поменьше (край шара, дальний конец конуса) или None — не достаёт."""
        lo, hi = span(m, t)
        b0, b1 = b or base(m, s, p)
        if s["t"] in ("cube", "cylinder"):
            return s if lo < b0 + (s["size"] if s["t"] == "cube" else tall(p)) and hi > b0 else None
        dz = max(0, lo - b1, b0 - hi)
        return s if not dz else dict(s, size=math.sqrt(s["size"] ** 2 - dz ** 2)) if dz < s["size"] else None

    def cells_at(m, s, p, t, b=None):
        """Задетые клетки на высоте фишки."""
        cut, cells = slice_at(m, s, p, t, b), {tuple(x) for x in p.get("cells") or []}
        return set() if cut is None else cells if cut is s else cells & set(G.aoe_cells(K.gdict(m), cut, p.get("rule") or "half"))

    def hits(m, c, row, role, high=None):
        """Кто задет: Мастеру — все (и спрятанные), игроку — только видимые. У каждого — укрытие от точки начала.
        high — сюда попадут те, кто в клетках области, но выше или ниже её."""
        gd, p = K.gdict(m), jload(row["props"])
        s = jload(row["geom"])
        b, flat = base(m, s, p), {tuple(x) for x in p.get("cells") or []}
        side, out = side_of(m, p.get("actor")), []
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (m["id"],)):
            if t["actor"].startswith("obj:") or not K.visible(t, m, "pl" if role != "gm" else "gm"):
                continue
            if gd["type"] == "square":
                sp = set(G.space_cells(gd, t["x"], t["y"], t["size"]))
                if not flat & sp:
                    continue
                got = cells_at(m, s, p, t, b) & sp
            elif not G.aoe_has(G.aoe_px(gd, s), t["x"], t["y"]):
                continue
            else:
                cut = slice_at(m, s, p, t, b)
                got = cut is not None and G.aoe_has(G.aoe_px(gd, cut), t["x"], t["y"])
            if not got:
                if high is not None:
                    high.append(K.token_name(t) + (f" ↑{t['elev']}" if t["elev"] > 0 else f" ↓{-t['elev']}" if t["elev"] else ""))
                continue
            kind = t["actor"].split(":")[0]
            d = {"id": t["id"], "name": K.token_name(t), "key": t["actor"] if kind in ("pc", "npc", "en") else "", "side": t["side"],
                 "ally": bool(side) and t["side"] == side, "self": bool(p.get("actor")) and t["actor"] == p.get("actor")}
            cv = K.cover_point(m, s["x"], s["y"], t, role, b[0])
            if cv and cv["level"]:
                d["cover"] = {"level": cv["level"], "name": cv["name"], "ac": cv["ac"]}
            if role == "gm" and t["hidden"]:
                d["hidden"] = True
            out.append(d)
        return out

    def view(out, m, role, uid):
        res = []
        for r in rows(m["id"]):
            p = jload(r["props"])
            t = carrier(m, p)
            if p.get("gone") or p.get("at") and (t is None or not K.visible(t, m, role)):          # ездит со спрятанной фишкой — выдала бы, где она
                continue
            d = {"id": r["id"], "s": jload(r["geom"]), "cells": p.get("cells") or [], "name": p.get("name", ""), "color": p.get("color", "fire"),
                 "wrap": bool(p.get("wrap")), "who": p.get("who", "")}
            if p.get("proposed"):
                d["proposed"] = True
            if r["owner_id"] == uid and role == "pl":
                d["mine"] = True
            if p.get("zone"):
                d["zone"] = {"text": p["zone"].get("text", ""), **({"conc": True} if p["zone"].get("conc") else {})} if role == "gm" else {}
                n = K.zone_left(m, p)
                if n is not None:
                    d["zone"]["left"] = n
            if p.get("sp"):
                d["sp"] = p["sp"]
            if t is not None:
                d["at"] = t["id"]
                if d["s"]["t"] not in ROUND:
                    d["off"] = p.get("off") or [0, 0]
            if role == "gm":
                d.update(actor=p.get("actor", ""), rule=p.get("rule", "half"))
            res.append(d)
        out["aoes"] = res

    base_extras = K.play_extras

    def extras(out, m, c, role, uid, args, full):
        base_extras(out, m, c, role, uid, args, full)
        view(out, m, role, uid)

    K.play_extras = extras

    def scan(m, c=None):
        """Зоны «пока концентрация»: заклинатель её потерял или держит уже другое заклинание — зона исчезает сама; области, которые
        ездят с фишками, — на их места. Возвращает свежую строку поля."""
        db, info = get_db(), K.actors(m["campaign_id"], "gm")["info"]
        changed = follow(m)
        changed = surround(m, c or a.get_campaign(m["campaign_id"]), info) or changed
        zs = [r for r in rows(m["id"]) if (jload(r["props"]).get("zone") or {}).get("conc")]
        for r in zs:
            p = jload(r["props"])
            conc = ((info.get(p.get("actor")) or {}).get("live") or {}).get("conc")
            if conc and p.get("sp") and conc.lower() != ((D.SPELLS_BY_ID.get(p["sp"]) or {}).get("name") or "").lower():
                conc = ""                      # концентрация есть, но на другом заклинании
            if conc and not p["zone"].get("seen"):
                p["zone"]["seen"] = 1
                db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"]))
                changed = True
            elif not conc and p["zone"].get("seen"):
                db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
                changed = True
                if p.get("gone"):              # Мастер её уже убрал
                    continue
                K.write_op(m, "note", [], {f"s{r['id']}": dict(r)}, {f"s{r['id']}": None}, f"⚠ Зона «{p.get('name') or 'область'}» исчезла: концентрация прервана")
        if not changed:
            return m
        forget(m["id"])
        db.commit()
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.aoe_scan = scan

    @app.route("/map/<int:mid>/aoe/spells")
    @a.login_required
    def vtt_aoe_spells(mid):
        """Заклинания с областью, которые может наложить заклинатель, — список для инструмента «Область»."""
        m, c, role = K.get_field(mid)
        if role == "tv":
            abort(403)
        key = caster(m, c, role, a.current_user()["id"], request.args.get("actor", ""))
        opts = a.actor_options(key, c["id"]) if key else {"spells": []}
        got = [s for s in (spell_of(sp["id"]) for sp in opts["spells"]) if s]
        return {"ok": True, "actor": key, "spells": sorted(got, key=lambda s: (s["level"], s["name"]))}

    @app.route("/map/<int:mid>/aoe", methods=["POST"])
    @a.login_required
    def vtt_aoe(mid):
        m, c, role = K.get_field(mid)
        db, f, u = get_db(), request.form, a.current_user()
        act, since = f.get("action", ""), f.get("since", type=int)
        if role == "tv":
            abort(403)
        gm = role == "gm"
        m = scan(m, c)          # сперва всё на свои места: фишки могли уйти, концентрация — кончиться
        if act == "add":
            s = clean_shape(f, m)
            if s is None:
                return K.fail("Не удалось прочитать область.")
            if len(rows(mid)) >= MAX_AOE:
                return K.fail("На поле слишком много областей, уберите лишние.", 409, "many")
            props = {"v": 1, "name": " ".join((f.get("name") or "").split())[:40], "color": f.get("color") if f.get("color") in COLORS else "fire",
                     "wrap": f.get("wrap") == "1", "rule": rule_of(c)}
            sp = None if a.own_spell_hidden(f.get("sp") or "") else spell_of(f.get("sp") or "")          # черновик Мастера игрок по номеру не поставит
            if sp:
                props.update(sp=sp["id"], name=props["name"] or sp["name"])
                if gm and sp["lasts"]:
                    props["zone"] = zone_of(sp)          # длящееся заклинание остаётся зоной само
            if gm:
                props["actor"] = f.get("actor") or ""
                props["who"] = "Мастер"
            else:
                if not a.players_can_act(c):
                    return K.fail("Сессия не идёт или Мастер не включил «Игроки сами вносят данные», поэтому область ставит Мастер.", 403, "frozen")
                if not K.vtt_rules(c).get("aoe_players", True):
                    return K.fail("Области ставит Мастер. Скажите ему, куда.", 403, "gm_only")
                ch = db.execute("SELECT id, name, veiled, joined FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' ORDER BY id", (c["id"], u["id"])).fetchone()
                secret = bool(ch) and (ch["veiled"] or not ch["joined"])        # тайный герой (загадка) область не подписывает
                props.update(proposed=True, actor=f"pc:{ch['id']}" if ch else "", who=ch["name"] if ch and not secret else u["username"])
                for old in rows(mid):          # у игрока одно предложение: новое заменяет прежнее
                    if old["owner_id"] == u["id"] and jload(old["props"]).get("proposed"):
                        db.execute("DELETE FROM vtt_shapes WHERE id = ?", (old["id"],))
            own = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ?", (mid, props["actor"])).fetchone() if sp and sp["ride"] and props["actor"] else None
            if own:
                for old in same(m, props["actor"], sp["id"]):          # у заклинателя такой круг один: у Мастера новый вместо прежнего
                    if gm:
                        db.execute("DELETE FROM vtt_shapes WHERE id = ?", (old["id"],))
                    elif not jload(old["props"]).get("gone"):
                        return K.fail(f"«{sp['name']}» уже вокруг фишки и ездит вместе с ней.", 409, "have")
                tie(m, s, props, own)
            props["cells"] = [list(x) for x in cells_for(m, s, props["rule"], props["wrap"])]
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, owner_id, created_at, updated_at) VALUES (?, 'aoe', ?, ?, ?, 'all', ?, ?, ?)",
                             (mid, s["t"], json.dumps(s), json.dumps(props, ensure_ascii=False), u["id"], now(), now())).lastrowid
            forget(mid)
            label = f"{SHAPES[s['t']]} {s['size']} фт." + (f" «{props['name']}»" if props["name"] else "")
            K.write_op(m, "edit", [], {f"s{sid}": None}, skey(sid), ("Область предложена (" + props["who"] + "): " if not gm else "Область: ") + label)
            return K.done(m, c, since, id=sid)
        r = next((x for x in rows(mid) if x["id"] == f.get("id", type=int) and not jload(x["props"]).get("gone")), None)
        if r is None:
            return K.fail("Область не найдена. Возможно, её уже убрали.", 409, "gone")
        p = jload(r["props"])
        mine = r["owner_id"] == u["id"] and p.get("proposed")
        if act == "targets":
            high = []
            return {"ok": True, "hits": hits(m, c, r, role, high), "high": high, "cells": len(p.get("cells") or []), **(K.zone_info(m, r) if gm else {})}
        if not gm and not (mine and act in ("edit", "del")):
            abort(403)
        before = {f"s{r['id']}": dict(r)}
        name = p.get("name") or SHAPES.get(r["shape"], "Область")
        if act == "del":
            if p.get("sp") and p.get("at") and (p.get("zone") or {}).get("conc"):          # пока концентрация держится, круг сам не вернётся
                db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(dict(p, gone=1), ensure_ascii=False), r["id"]))
            else:
                db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],))
            forget(mid)
            K.write_op(m, "edit", [], before, skey(r["id"]), f"Область «{name}» убрана")
            return K.done(m, c, since)
        if act == "apply":                    # «Открыть действие»: форма «⚡ Действие» с отмеченными целями
            actor = f.get("actor") or p.get("actor") or ""
            if actor.split(":")[0] not in ("pc", "npc", "en") or not a.can_act_key(actor, c):
                return K.fail("Не ясно, кто действует: выделите фишку заклинателя (героя, НПС или участника боя) и нажмите ещё раз.", 409, "actor")
            keys = [h["key"] for h in hits(m, c, r, "gm") if h["key"] and not (h["self"] and f.get("self") != "1")]
            keys += a.break_aoe_keys(m, jload(r["geom"]), K.gdict(m))          # преграды, которым Мастер включил «Урон по области»
            return {"ok": True, "url": url_for("action", cid=c["id"], actor=actor, t=",".join(keys), ty="spell", pick=f"src-spell={p['sp']}" if p.get("sp") else None, aoe=r["id"], next=url_for("campaign_map", cid=c["id"], f=mid)), "targets": len(keys)}
        if act == "edit":
            was = jload(r["geom"])
            s = clean_shape(f, m, was)
            if s is None:
                return K.fail("Не удалось прочитать область.")
            t, word = carrier(m, p), ""
            if gm and f.get("at") == "0":
                untie(s, p)
                word = "осталась на месте"
            elif gm and f.get("at") == "1":
                t = under(m, s, f.get("tok", type=int), p)
                if t is None:
                    return K.fail("Выделите фишку, с которой будет ездить область.", 409, "no_token")
                tie(m, s, p, t)
                word = f"ездит с фишкой ({K.token_name(t)})"
            elif t is not None:
                if math.hypot(s["x"] - was["x"], s["y"] - was["y"]) < 1:          # сменили размер или форму: остаётся на фишке
                    seat(m, s, p, t)
                elif s["t"] in ROUND:                                             # круг увели с фишки
                    untie(s, p)
                else:
                    tie(m, s, p, t)
            for key, limit in (("name", 40),):
                if f.get(key) is not None:
                    p[key] = " ".join(f.get(key).split())[:limit]
            if f.get("color") in COLORS:
                p["color"] = f.get("color")
            if f.get("wrap") is not None:
                p["wrap"] = f.get("wrap") == "1"
            if gm:
                if f.get("actor") is not None:
                    p["actor"] = f.get("actor")
                if f.get("accept") == "1":
                    p.pop("proposed", None)
                    for old in same(m, p.get("actor"), p.get("sp")) if p.get("at") and p.get("sp") else ():
                        if old["id"] != r["id"]:
                            db.execute("DELETE FROM vtt_shapes WHERE id = ?", (old["id"],))
                    sp = spell_of(p.get("sp") or "")
                    if sp and sp["lasts"]:
                        p["zone"] = zone_of(sp)
                if f.get("zone") is not None:
                    if f.get("zone") == "1":
                        old = p.get("zone") or (zone_of(spell_of(p["sp"])) if spell_of(p.get("sp") or "") else {})
                        p["zone"] = dict(old, text=(f.get("text") or old.get("text") or "").strip()[:200],
                                         conc=f.get("conc") == "1" if f.get("conc") is not None else bool(old.get("conc")))
                        bad = K.zone_edit(m, p, f)
                        if bad:
                            return K.fail(bad)
                    else:
                        p.pop("zone", None)
            p["cells"] = [list(x) for x in cells_for(m, s, p.get("rule") or rule_of(c), p.get("wrap"))]
            db.execute("UPDATE vtt_shapes SET shape = ?, geom = ?, props = ?, updated_at = ? WHERE id = ?", (s["t"], json.dumps(s), json.dumps(p, ensure_ascii=False), now(), r["id"]))
            forget(mid)
            K.write_op(m, "edit", [], before, skey(r["id"]), f"Область «{name}»: " + (word or ("принята" if f.get("accept") == "1" else "оставлена зоной" if f.get("zone") == "1" else "изменена")))
            return K.done(m, c, since)
        return K.fail("Неизвестное действие.")

    def refresh_cells(m):
        """Стены или двери изменились — пересчитать задетые клетки стоящих областей (вызывается из маршрута стен)."""
        db = get_db()
        for r in rows(m["id"]):
            p = jload(r["props"])
            cells = [list(x) for x in cells_for(m, jload(r["geom"]), p.get("rule", "half"), p.get("wrap"))]
            if cells != p.get("cells"):
                p["cells"] = cells
                db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"]))
        forget(m["id"])

    K.aoe_refresh = refresh_cells
    K.aoe_hits, K.aoe_forget, K.aoe_rows, K.aoe_follow = hits, forget, rows, follow
    K.aoe_cells_at, K.aoe_slice = cells_at, slice_at
    K.aoe_zone = lambda p: p.get("zone") or next((zone_of(sp) for sp in [spell_of(p.get("sp") or "")] if sp and sp["lasts"]), None)
