"""Поле, фаза 7: тактика — укрытие, линия обзора, подсказки атаки, атаки по возможности, фланг.

Укрытие — способом Руководства Мастера (с. 251): из угла пространства атакующего — четыре линии к углам одной клетки
цели; перекрыта 1–2 — половинное, 3 — три четверти, все 4 — полное. Атакующий выбирает лучший для себя угол и клетку.
Перекрывают: стены, закрытые двери, окна (полностью), решётки (не больше трёх четвертей), низкие преграды и чужие
пространства (не больше половинного). Углы клеток берутся с малым отступом внутрь: стена, вдоль которой стоят оба,
и косяк двери, в которую смотрят прямо, укрытия не дают.

«Прицел» (GET /map/<id>/aim) отдаёт факты о паре «кто — в кого»: расстояние от края до края, укрытие и его причину,
линии для показа, видят ли они друг друга, цель ничком, враг вплотную, фланг. Эти же факты — строкой в «⚡ Действии».
Атака по возможности: на пути фишки, идущей своим движением в бою, — у кого из врагов она выходит из досягаемости.

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import math

from flask import abort, request

from . import vtt_geom as G

COVER = {0: ("нет", 0), 1: ("½", 2), 2: ("¾", 5), 3: ("полное", None)}
WALL_WORD = {"wall": "за стеной", "door": "за дверью", "secret": "за стеной", "window": "за окном", "invisible": "за невидимой стеной",
             "grate": "за решёткой", "low": "за низкой преградой"}
WALL_CLASS = {"wall": 3, "door": 3, "secret": 3, "window": 3, "invisible": 3, "grate": 2, "low": 1}
OUT = {"paralyzed", "stunned", "unconscious", "petrified", "incapacitated"}
EPS, INSET = .75, .04


def seg_rect(ax, ay, bx, by, x0, y0, x1, y1):
    """Пересекает ли отрезок прямоугольник (или лежит внутри)."""
    if x0 <= ax <= x1 and y0 <= ay <= y1 or x0 <= bx <= x1 and y0 <= by <= y1:
        return True
    return (G.seg_hit(ax, ay, bx, by, x0, y0, x1, y0) or G.seg_hit(ax, ay, bx, by, x1, y0, x1, y1)
            or G.seg_hit(ax, ay, bx, by, x1, y1, x0, y1) or G.seg_hit(ax, ay, bx, by, x0, y1, x0, y0))


def line_class(ax, ay, bx, by, walls, boxes):
    """Чем перекрыта линия от угла к углу: (класс 0–3, причина). Линия чуть укорочена с концов: стена, вдоль которой
    стоят оба, не считается; стена, чей конец линия задевает по пути, — считается."""
    ln = math.hypot(bx - ax, by - ay)
    if ln < 2 * EPS + 1e-6:
        return 0, ""
    ux, uy = (bx - ax) / ln, (by - ay) / ln
    ax, ay, bx, by = ax + ux * EPS, ay + uy * EPS, bx - ux * EPS, by - uy * EPS
    best, why = 0, ""
    for cls, word, s in walls:
        if cls > best and G.seg_hit(ax, ay, bx, by, s[0], s[1], s[2], s[3]):
            best, why = cls, word
            if best == 3:
                return best, why
    if best < 1:
        for name, r in boxes:
            if seg_rect(ax, ay, bx, by, *r):
                return 1, "за существом: " + name
    return best, why


def cover_of(g, a_cells, t_cells, walls, boxes, point=None):
    """Укрытие цели от атакующего. Возвращает {level 0–3, why, lines: [[x1, y1, x2, y2, перекрыта]]} — лучший для атакующего
    вариант. point — вместо углов атакующего одна точка (точка начала области). Только для квадратной сетки."""
    px, py = g["px"], g.get("py") or g["px"]

    def corners(c):
        # углы берутся с небольшим отступом внутрь клетки: линия вдоль стены коридора или по косяку двери не считается перекрытой
        x, y, dx, dy = g["ox"] + c[0] * px, g["oy"] + c[1] * py, px * INSET, py * INSET
        return [(x + dx, y + dy), (x + px - dx, y + dy), (x + px - dx, y + py - dy), (x + dx, y + py - dy)]
    froms = [tuple(point)] if point is not None else sorted({p for c in a_cells for p in corners(c)})
    best = None
    for tc in t_cells:
        tcs = corners(tc)
        for f in froms:
            lines, classes = [], []
            for q in tcs:
                cls, why = line_class(f[0], f[1], q[0], q[1], walls, boxes)
                classes.append((cls, why))
                lines.append([f[0], f[1], q[0], q[1], cls > 0])
            blocked = [c for c in classes if c[0] > 0]
            n = len(blocked)
            by_count = 0 if n == 0 else 1 if n <= 2 else 2 if n == 3 else 3
            cap = 3 if sum(1 for c in classes if c[0] == 3) == 4 else 2 if sum(1 for c in classes if c[0] >= 2) >= 3 else 1 if n else 0
            level = min(by_count, cap)
            why = max(blocked, key=lambda c: c[0])[1] if blocked and level else ""
            cand = (level, n, {"level": level, "why": why, "lines": lines})
            if best is None or cand[:2] < best[:2]:
                best = cand
                if level == 0 and n == 0:
                    return best[2]
    return best[2] if best else {"level": 0, "why": "", "lines": []}


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def rules(c):
        r = K.vtt_rules(c)
        return {"flank": bool(r.get("flank")), "aoo": r["aoo"]}

    def cover_walls(m):
        out = []
        for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ?", (m["id"],)):
            if w["kind"] in ("door", "secret") and w["door"] in ("open", "broken"):
                continue
            cls = WALL_CLASS.get(w["kind"], 0)
            if cls == 3 and not w["flags"] & 9:          # Мастер снял «не пройти» и «область не проходит» — это уже не укрытие
                cls = 0
            if cls:
                out.append((cls, WALL_WORD.get(w["kind"], "за преградой"), (w["x1"], w["y1"], w["x2"], w["y2"])))
        return out

    def sight_walls(m):
        return [(w["x1"], w["y1"], w["x2"], w["y2"]) for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ?", (m["id"],))
                if w["flags"] & 2 and not (w["kind"] in ("door", "secret") and w["door"] in ("open", "broken"))]

    def live_of(t, info):
        i = info.get(t["actor"])
        return (i.get("live") or {}) if i is not None else {"dead": bool(jload(t["data"]).get("dead"))}

    def conds_of(t, info):
        return {x["k"] for x in live_of(t, info).get("conds") or []}

    def is_out(t, info):
        live = live_of(t, info)
        return bool(live.get("dead") or live.get("down") or conds_of(t, info) & OUT)

    def hostile(x, y):
        return x["side"] != y["side"] and "neutral" not in (x["side"], y["side"])

    def box_of(g, t):
        cells = G.space_cells(g, t["x"], t["y"], t["size"])
        px, py = g["px"], g.get("py") or g["px"]
        x0, x1 = min(c[0] for c in cells), max(c[0] for c in cells) + 1
        y0, y1 = min(c[1] for c in cells), max(c[1] for c in cells) + 1
        return (g["ox"] + x0 * px + 2, g["oy"] + y0 * py + 2, g["ox"] + x1 * px - 2, g["oy"] + y1 * py - 2)

    def can_see(m, v, x, y, info, sight=None):
        """Видит ли существо v точку: прямая без преград «не видно» и свет с поправкой на его чувства (при тумане «по зрению»)."""
        if "blinded" in conds_of(v, info):
            s = K.senses_of(v, info)
            ft = math.hypot(x - v["x"], y - v["y"]) / (m["grid_px"] or 70.0) * (m["grid_ft"] or 5)
            return bool(s.get("blindsight") and s["blindsight"] >= ft - 2.5)
        ln = math.hypot(x - v["x"], y - v["y"])
        if ln > 2 * EPS:
            ux, uy = (x - v["x"]) / ln, (y - v["y"]) / ln
            ax, ay, bx, by = v["x"] + ux * EPS, v["y"] + uy * EPS, x - ux * EPS, y - uy * EPS
            for s in (sight if sight is not None else sight_walls(m)):
                if G.seg_hit(ax, ay, bx, by, *s):
                    return False
        if K.fog_mode(m) not in ("vision", "both"):
            return True
        if K.vision_level(m, "light", x, y) > 0:
            return True
        s = K.senses_of(v, info)
        ft = ln / (m["grid_px"] or 70.0) * (m["grid_ft"] or 5)
        return any(r and r >= ft - 2.5 for r in (s.get("darkvision"), s.get("blindsight"), s.get("truesight"), 120 if s.get("devil") else 0))

    def others(m, skip, role):
        return [t for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (m["id"],))
                if t["id"] not in skip and not t["actor"].startswith("obj:") and K.visible(t, m, "pl" if role != "gm" else "gm")]

    def reach_of(t):
        v = jload(t["data"]).get("reach")
        return v if isinstance(v, int) and 5 <= v <= 60 else 5

    def between(g, at, tt, o):
        """На высоте ли линии удара стоит третий: летящий над головами укрытия не даёт, и над стоящим удар проходит свободно."""
        if not (at["elev"] or tt["elev"] or o["elev"]):
            return True
        mid = lambda t: t["elev"] + 2.5 * max(1, G.SIZES.get(t["size"], 1))  # noqa: E731
        dx, dy = tt["x"] - at["x"], tt["y"] - at["y"]
        k = max(0, min(1, ((o["x"] - at["x"]) * dx + (o["y"] - at["y"]) * dy) / (dx * dx + dy * dy))) if dx or dy else 0
        return o["elev"] <= mid(at) + k * (mid(tt) - mid(at)) <= o["elev"] + 5 * max(1, G.SIZES.get(o["size"], 1))

    def aim(m, c, at, tt, role):
        """Факты о паре «атакующий — цель» для подсказок атаки."""
        g, r = K.gdict(m), K.vtt_rules(c)
        info = K.actors(m["campaign_id"], "gm")["info"]
        a_cells, t_cells = G.space_cells(g, at["x"], at["y"], at["size"]), G.space_cells(g, tt["x"], tt["y"], tt["size"])
        ft = G.feet(g, G.gap(g, a_cells, t_cells, r.get("diag", "555"), K.up(g, at, tt)))
        out = {"ft": ft, "from": at["id"], "to": tt["id"], "reach": reach_of(at), "hints": []}
        if tt["elev"] != at["elev"]:
            out["up"] = tt["elev"] - at["elev"]
        rest = others(m, (at["id"], tt["id"]), role)
        alive = [o for o in rest if not live_of(o, info).get("dead")]
        same = K.shares(at) | K.shares(tt)          # всадник и скакун делят одно место: друг другу и своим целям они не препятствие
        if g["type"] == "square":
            cv = cover_of(g, a_cells, t_cells, cover_walls(m), [(K.token_name(o), box_of(g, o)) for o in alive if o["id"] not in same and between(g, at, tt, o)])
            out["cover"] = {"level": cv["level"], "name": COVER[cv["level"]][0], "ac": COVER[cv["level"]][1], "why": cv["why"], "lines": [[round(v, 1) if i < 4 else v for i, v in enumerate(ln)] for ln in cv["lines"]]}
        sight = sight_walls(m)
        sees, seen = can_see(m, at, tt["x"], tt["y"], info, sight), can_see(m, tt, at["x"], at["y"], info, sight)
        out["sees"], out["seen"] = sees, seen
        hints = out["hints"]
        if not sees:
            hints.append({"k": "blind", "sign": "dis", "text": "не видит цель — помеха"})
        if not seen:
            hints.append({"k": "unseen", "sign": "adv", "text": "цель не видит атакующего — преимущество"})
        if "prone" in conds_of(tt, info):
            hints.append({"k": "prone", "sign": "adv" if ft <= 5 else "dis", "text": "цель ничком: " + ("в 5 футах — преимущество" if ft <= 5 else "дальше 5 футов — помеха")})
        near = [o for o in alive if hostile(at, o) and not is_out(o, info) and K.gap(m, o, at) <= 1 and can_see(m, o, at["x"], at["y"], info, sight)]
        if hostile(at, tt) and ft <= 5 and not is_out(tt, info) and seen:
            near.append(tt)
        if near:
            hints.append({"k": "close", "sign": "dis", "ranged": True, "text": "враг вплотную (" + K.token_name(near[0]) + ") — помеха дальнобойным атакам"})
        if r.get("flank") and ft <= 5 and g["type"] == "square" and sees:
            tx, ty = tt["x"], tt["y"]
            lim = .3 * g["px"]
            for o in alive:
                if hostile(o, tt) and not hostile(o, at) and not is_out(o, info) and K.gap(m, o, tt) <= 1:
                    # линия между центрами союзников проходит через центр врага — противоположные стороны или углы
                    if G.seg_dist(tx, ty, at["x"], at["y"], o["x"], o["y"]) <= lim and (at["x"] - tx) * (o["x"] - tx) + (at["y"] - ty) * (o["y"] - ty) < 0:
                        hints.append({"k": "flank", "sign": "adv", "melee": True, "text": "фланг (" + K.token_name(o) + " напротив) — преимущество рукопашным атакам"})
                        break
        hints.extend(K.weather_hints(m))          # погода: сильный ветер — помеха дальнобойным атакам оружием
        return out

    def text_of(d):
        """Одна строка для «⚡ Действия»: «30 фт. · укрытие ½ (+2 к КД) — за существом: Гоблин 2 · не видит цель — помеха»."""
        parts = [f"{d['ft']} фт."] + ([f"цель {'выше' if d['up'] > 0 else 'ниже'} на {abs(d['up'])} фт."] if d.get("up") else [])
        cv = d.get("cover")
        if cv and cv["level"]:
            parts.append("укрытие " + cv["name"] + (f" (+{cv['ac']} к КД и спасброскам Ловкости)" if cv["ac"] else " — цель нельзя выбрать напрямую") + (" — " + cv["why"] if cv["why"] else ""))
        parts += [h["text"] for h in d["hints"]]
        return " · ".join(parts)

    def my_token(m, uid, info, tid=None):
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ?" + (" AND id = ?" if tid else ""), (m["id"],) + ((tid,) if tid else ())):
            if t["actor"].startswith(("pc:", "en:") if tid else "pc:") and (info.get(t["actor"]) or {}).get("owner") == uid:
                return t
        return None

    @app.route("/map/<int:mid>/aim")
    @a.login_required
    def vtt_aim(mid):
        """Прицел: расстояние, укрытие с линиями, подсказки. Мастер — любая пара; игрок — от своей фишки к видимой цели."""
        m, c, role = K.get_field(mid)
        if role == "tv":
            abort(403)
        db = get_db()
        at = db.execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (request.args.get("from", type=int), mid)).fetchone()
        tt = db.execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (request.args.get("to", type=int), mid)).fetchone()
        if at is None or tt is None or at["id"] == tt["id"]:
            return K.fail("Выберите атакующего и цель.", 409, "gone")
        if role != "gm":
            info = K.actors(m["campaign_id"], role)["info"]
            mine = my_token(m, a.current_user()["id"], info, at["id"])
            if mine is None or not K.visible(tt, m, role):
                return K.fail("Прицел можно вести только от своей фишки к видимой цели.", 403, "foreign")
        d = aim(m, c, at, tt, role)
        d.update(ok=True, text=text_of(d), rules=rules(c), strike=K.strike(m, c, at, tt, role, d))
        return d

    @app.route("/campaign/<int:cid>/field-aim")
    @a.login_required
    def vtt_field_aim(cid):
        """Подсказки поля для «⚡ Действия»: {ключ цели: строка} — от фишки действующего ко всем видимым фишкам того же поля."""
        c = a.my_campaign(cid)
        actor = request.args.get("actor", "")
        db = get_db()
        at = db.execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?", (cid, actor)).fetchone()
        if at is None or not actor:
            return {"ok": True, "hints": {}}
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (at["map_id"],)).fetchone()
        admin = a.is_admin()
        if not admin:
            info = K.actors(cid, "pl")["info"]
            if not m["published"] or (info.get(actor) or {}).get("owner") != a.current_user()["id"]:
                return {"ok": True, "hints": {}}
        role = "gm" if admin else "pl"
        out = {}
        for tt in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND id != ?", (m["id"], at["id"])).fetchall():
            kind = tt["actor"].split(":")[0]
            if kind not in ("pc", "npc", "en") or not K.visible(tt, m, role):
                continue
            out[tt["actor"]] = text_of(aim(m, c, at, tt, role))
        return {"ok": True, "hints": out, "field": m["title"]}

    def pair(cid, akey, tkey):
        """Две фишки одного поля, обе видны смотрящему: (поле, фишка, фишка, роль) или None."""
        db = get_db()
        at = db.execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?",
                        (cid, akey)).fetchone()
        tt = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ?", (at["map_id"], tkey)).fetchone() if at else None
        if at is None or tt is None:
            return None
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (at["map_id"],)).fetchone()
        role = "gm" if a.is_admin() else "pl"
        if role != "gm" and (not m["published"] or not K.visible(tt, m, role)):
            return None
        return m, at, tt, role

    def pair_aim(cid, akey, tkey):
        """Факты поля для окна броска атаки (turntables/combat_plus.py): пара фишек на одном поле или None."""
        p = pair(cid, akey, tkey)
        return aim(p[0], a.get_campaign(cid), *p[1:]) if p else None

    def pair_ft(cid, akey, tkey):
        """Только футы между двумя участниками или None. Список боя не нужен: его самого считают вместе с аурами (turntables/auras.py)."""
        p = pair(cid, akey, tkey)
        if p is None:
            return None
        return G.feet(K.gdict(p[0]), K.gap(*p[:3], K.vtt_rules(a.get_campaign(cid)).get("diag", "555")))

    a.vtt_pair_aim, a.vtt_pair_ft = pair_aim, pair_ft

    def token_at(cid, key):
        return get_db().execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?",
                                (cid, key)).fetchone()

    def spot(cid, key):
        """Место фишки участника — где упал выбитый предмет (turntables/disarm.py); None — фишки на поле нет."""
        t = token_at(cid, key)
        return {"map": t["map_id"], "x": t["x"], "y": t["y"]} if t else None

    def spot_ft(cid, key, s):
        """Сколько футов от фишки участника до места; None — не на одном поле."""
        t = token_at(cid, key) if s else None
        if t is None or t["map_id"] != s["map"]:
            return None
        m = a.get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (s["map"],)).fetchone()
        g = K.gdict(m)
        return G.feet(g, G.gap(g, G.space_cells(g, t["x"], t["y"], t["size"]), G.space_cells(g, s["x"], s["y"], "medium"),
                               K.vtt_rules(a.get_campaign(cid)).get("diag", "555")))

    a.vtt_spot, a.vtt_spot_ft = spot, spot_ft

    # ---------------- атака по возможности ----------------
    def reaction_spent(t, info):
        cb = (info.get(t["actor"]) or {}).get("cb")
        if not cb:
            return False
        row = get_db().execute("SELECT econ FROM combatants WHERE id = ?", (cb,)).fetchone()
        return bool(row and (jload(row["econ"]).get("reaction") or a.reaction_ban(t["actor"])))

    def aoo_on_path(m, c, t, cells, info, role):
        """У кого из врагов фишка выходит из досягаемости на этом пути: [(название, видит ли его игрок)]."""
        if rules(c)["aoo"] == "off":
            return []
        return [(K.token_name(o), not o["hidden"] and K.visible(o, m, "pl")) for o in leaving(m, t, cells, info)
                if not reaction_spent(o, info)]

    def leaving(m, t, cells, info):
        """Из досягаемости каких врагов фишка выходит на этом пути (и они её видят) — их фишки."""
        return [o for o, _ in leaving_at(m, t, cells, info)]

    def leaving_at(m, t, cells, info):
        """То же с номером последней клетки пути, где фишку ещё достают: [(фишка врага, номер)]."""
        if len(cells) < 2:
            return []
        g, out = K.gdict(m), []
        base = G.space_cells(g, t["x"], t["y"], t["size"])
        c0 = cells[0]
        sight = sight_walls(m)
        for o in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND id != ?", (m["id"], t["id"])):
            if o["actor"].startswith("obj:") or not hostile(t, o) or is_out(o, info):
                continue
            sp, reach, high = G.space_cells(g, o["x"], o["y"], o["size"]), reach_of(o), K.up(g, t, o)
            prev = None
            for n, cc in enumerate(cells):
                here = [(b[0] + cc[0] - c0[0], b[1] + cc[1] - c0[1]) for b in base]
                d = G.feet(g, G.gap(g, here, sp, up=high))
                if prev is not None and prev[0] <= reach < d:
                    px, py = G.cell_center(g, prev[1])
                    if can_see(m, o, px, py, info, sight):
                        out.append((o, n - 1))
                    break
                prev = (d, cc)
        return out

    def leaving_up(m, t, to, info):
        """Из чьей досягаемости фишка уходит, поднявшись или спустившись на высоту to: [(фишка врага, 0)]."""
        g, out, sight = K.gdict(m), [], sight_walls(m)
        for o in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND id != ?", (m["id"], t["id"])):
            if o["actor"].startswith("obj:") or not hostile(t, o) or is_out(o, info):
                continue
            if G.feet(g, K.gap(m, t, o)) <= reach_of(o) < G.feet(g, K.gap(m, dict(t, elev=to), o)) and can_see(m, o, t["x"], t["y"], info, sight):
                out.append((o, 0))
        return out

    def marked_of(m, t, foes):
        """«Пометка» (turntables/marking.py): кто из этих врагов пометил существо и ударит вслед: [(ключ, имя, имя фишки)]."""
        who = {k: n for k, n, why in a.mark_hunters(m["campaign_id"], t["actor"]) if not why}
        return [(o["actor"], who[o["actor"]], K.token_name(o)) for o in foes if o["actor"] in who]

    def marked_on_path(m, t, cells, info):
        return marked_of(m, t, leaving(m, t, cells, info))

    K.aoo_on_path, K.marked_on_path, K.leaving_at, K.reaction_spent = aoo_on_path, marked_on_path, leaving_at, reaction_spent
    K.aoo_on, K.leaving_up, K.marked_of = (lambda c: rules(c)["aoo"]), leaving_up, marked_of

    def cover_point(m, x, y, tt, role, z=0):
        """Укрытие существа от точки начала области (бонус к спасброску Ловкости): {level, name, ac} или None."""
        g = K.gdict(m)
        if g["type"] != "square":
            return None
        info = K.actors(m["campaign_id"], "gm")["info"]
        at = {"x": x, "y": y, "elev": z, "size": "medium"}
        alive = [o for o in others(m, {tt["id"]} | K.shares(tt), role) if not live_of(o, info).get("dead") and between(g, at, tt, o)]          # скакун всадника не укрывает, и наоборот
        boxes = [(K.token_name(o), b) for o, b in ((o, box_of(g, o)) for o in alive) if not (b[0] <= x <= b[2] and b[1] <= y <= b[3])]
        cv = cover_of(g, [], G.space_cells(g, tt["x"], tt["y"], tt["size"]), cover_walls(m), boxes, point=(x, y))
        return {"level": cv["level"], "name": COVER[cv["level"]][0], "ac": COVER[cv["level"]][1]}

    K.cover_point = cover_point

    def set_reach(m, c):
        """Досягаемость существа за фишкой (5 футов по умолчанию; 10 — глефа, алебарда, длинные лапы)."""
        f, db = request.form, get_db()
        try:
            ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:100]
        except (ValueError, TypeError):
            ids = []
        rows = K.token_rows(m["id"], ids)
        v = f.get("reach", type=int)
        if not rows or v is None or not (5 <= v <= 60):
            return K.fail("Досягаемость: от 5 до 60 футов.")
        for t in rows.values():
            data = jload(t["data"])
            data["reach"] = v - v % 5
            db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
        K.write_op(m, "edit", list(rows), rows, K.token_rows(m["id"], list(rows)), ", ".join(K.token_name(t) for t in list(rows.values())[:3]) + f": досягаемость {v} фт.")
        return K.done(m, c, f.get("since", type=int))

    K.set_reach = set_reach
    base_extra = K.token_extra

    def token_extra(d, t, role, info, ctx):
        base_extra(d, t, role, info, ctx)
        if role == "gm":
            d["reach"] = reach_of(t)
            if d.get("cb"):                      # участнику боя — что он может подобрать с земли (turntables/disarm.py)
                if "ground" not in ctx:
                    cid = get_db().execute("SELECT campaign_id FROM campaign_maps WHERE id = ?", (t["map_id"],)).fetchone()[0]
                    ctx["ground"] = (cid, a.ground_lying(cid))
                cid, lst = ctx["ground"]
                d["ground"] = a.ground_reach(cid, t["actor"], lst) if lst else []

    K.token_extra = token_extra
