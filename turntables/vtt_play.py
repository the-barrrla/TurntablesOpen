"""Поле, фаза 2: измерение и движение.

Счёт движения за ход (скорость из листа или статблока, Рывок, Отход, «Встать», ползком, труднопроходимая местность, чужие
пространства, правило диагоналей), ходы игроков (свой герой, свой ход, пауза, «по заявке», «Разрешить ход сейчас»),
линейки (закреплённые и общие), кисть труднопроходимой местности. Геометрия — turntables/vtt_geom.py.

Подключается из turntables/vtt.py: install(a, K), где K — общие помощники модуля поля (доступ, состояние, операции).
Правило то же: сервер решает сам — интерфейс может ошибаться, отказ приходит с причиной.
"""
import json
import time

from flask import abort, request
from werkzeug.datastructures import MultiDict

from . import speeds as S
from . import vtt_geom as G

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_shapes (       -- фигуры поля: местность, а дальше — области, комнаты тумана, рисунки, метки, ловушки
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    layer      TEXT NOT NULL,                 -- zone | aoe | room | draw | label | pin | trap | cache | start | sound | portal | clue
    shape      TEXT NOT NULL DEFAULT '',      -- cells | circle | cone | cube | line | cylinder | wall | poly | rect | path | point
    geom       TEXT NOT NULL DEFAULT '{}',
    props      TEXT NOT NULL DEFAULT '{}',
    vis        TEXT NOT NULL DEFAULT 'gm',    -- all | gm | self | noticed
    tv_hide    INTEGER NOT NULL DEFAULT 0,
    owner_id   INTEGER,
    expires_at TEXT NOT NULL DEFAULT '',
    rev        INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_vtt_shapes_map ON vtt_shapes(map_id);
CREATE TABLE IF NOT EXISTS vtt_requests (     -- заявки игроков на ход (режим «По заявке»): Мастер принимает или отклоняет
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    user_id    INTEGER,
    token_id   INTEGER NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'move',
    data       TEXT NOT NULL DEFAULT '{}',    -- {x, y, path, ft, base}
    status     TEXT NOT NULL DEFAULT 'wait',  -- wait | ok | no
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS vtt_rulers (       -- линейки: незакреплённая — одна на человека, живёт 10 секунд; закреплённые — пока не уберут
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    user_id    INTEGER,
    pts        TEXT NOT NULL DEFAULT '[]',
    pin        INTEGER NOT NULL DEFAULT 0,
    share      INTEGER NOT NULL DEFAULT 0,
    who        TEXT NOT NULL DEFAULT '',
    updated_at REAL NOT NULL
);
"""

# состояния, с которыми скорость 0 (Книга игрока, приложение A)
STOP = {"grappled": "схвачен", "restrained": "опутан", "paralyzed": "парализован", "stunned": "ошеломлён",
        "unconscious": "без сознания", "petrified": "окаменел"}
MODES = {"walk": "пешком", "fly": "летая", "swim": "плавая", "climb": "лазая", "burrow": "копая"}
SIZE_RANK = {"tiny": 0, "small": 1, "medium": 2, "large": 3, "huge": 4, "gargantuan": 5}
DIAGS = {"555": "5/5/5 (Книга игрока)", "5105": "5/10/5 (Руководство Мастера)", "euclid": "По линейке"}
PLAYER_MOVES = {"self": "Сами", "request": "По заявке", "gm": "Только Мастер"}
DEFAULTS = {"diag": "555", "dd": "x2", "player_moves": "self", "ruler_gm_share": False, "ruler_pl_share": True, "pause_off_on_combat": True,
            "doors_players": True, "flank": False, "aoo": "all", "aoe_rule": "half", "aoe_players": True, "draw_players": False, "encounter": True, "quiet": False,
            "zones_auto": True, "reach": True}
AOO = ("all", "gm", "hint", "off")          # атаки по возможности: спрашивать всех, только за врагов Мастера, подсказывать, молчать
# зоны местности (3.13): вид → название; SLOW — клетка стоит вдвое
ZONES = {"difficult": "Труднопроходимая", "water": "Вода по колено", "deep": "Глубокая вода", "ice": "Скользкий лёд", "pit": "Обрыв, яма",
         "portal": "Переход", "start": "Стартовая зона"}
SLOW = ("difficult", "water", "ice")
OVER = ("fly", "burrow")         # над землёй и под ней: местность, стоящие на земле и ловушки не мешают
RULER_TTL, REQ_TTL, MAX_PATH, MAX_TERRAIN, MAX_PINS = 10, 120, 400, 5000, 12


def clean_rules(form, old):
    """Настройки поля из формы настроек кампании (раздел «Поле») поверх прежних."""
    out = dict(old)
    out["v"] = 1
    if form.get("vtt_diag") in DIAGS:
        out["diag"] = form.get("vtt_diag")
    if form.get("vtt_dd") in ("x2", "+5"):
        out["dd"] = form.get("vtt_dd")
    if form.get("vtt_moves") in PLAYER_MOVES:
        out["player_moves"] = form.get("vtt_moves")
    if form.get("vtt_aoo") in AOO:
        out["aoo"] = form.get("vtt_aoo")
    if form.get("vtt_aoe_rule") in ("half", "any", "center"):
        out["aoe_rule"] = form.get("vtt_aoe_rule")
    for key in ("ruler_gm_share", "ruler_pl_share", "pause_off_on_combat", "number_on_reveal", "tv_on_combat", "doors_players", "flank", "aoe_players", "draw_players", "encounter", "quiet", "zones_auto", "reach"):
        out[key] = bool(form.get("vtt_" + key))
    return out


def aoo_of(v):
    """Настройка «Атаки по возможности»; раньше была просто «да / нет»."""
    return v if v in AOO else "off" if v is False else "all"


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    def gdict(m):
        px = m["grid_px"] or 70.0
        return {"type": m["grid_type"], "px": px, "py": m["grid_px_y"] or px, "ox": m["grid_ox"] or 0.0, "oy": m["grid_oy"] or 0.0, "ft": m["grid_ft"] or 5}

    K.gdict, K.size_rank = gdict, SIZE_RANK

    def tkey(t):
        kind = t["actor"].split(":")[0]
        return t["actor"] if kind in ("pc", "npc", "en") else f"t:{t['id']}"

    # ---------------- чей ход: настоящий порядок (со спрятанными участниками), без взгляда зрителя ----------------
    def context(m):
        """Что нужно знать о бое на этом поле: {stamp: (бой, раунд, участник), turn: ключ фишки, name}; вне боя — пусто."""
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (m["campaign_id"],)).fetchone()
        ctx = {"stamp": None, "turn": None, "turns": set(), "name": "", "pause": bool(jload(m["settings"]).get("pause")), "econ": {}}
        if cb is None or cb["map_id"] != m["id"]:
            return ctx
        order = a.combat_order(cb["id"])
        if not order:
            return ctx
        cur = order[min(cb["turn"], len(order) - 1)]
        if cur["initiative"] is None:
            return ctx
        akey = lambda r: f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}"  # noqa: E731
        group = a.turn_group_at(m["campaign_id"], order, cb["turn"]) if hasattr(a, "turn_group_at") else [cur]
        # общий ход героев: двигаются все герои группы, счёт футов у каждого свой
        ctx.update(stamp=(cb["id"], cb["round"], cur["id"]), turn=akey(cur), turns={akey(r) for r in group} | {akey(cur)}, name=cur["name"], cb=cur["id"],
                   econ={akey(r): jload(r["econ"]) for r in order})
        return ctx

    K.play_context = context

    # ---------------- бюджет движения ----------------
    def pace_of(t, info):
        """От чего зависят скорости существа: у участника кампании — всё, что знает панель «Мой ход» (turn_panel.speeds_now), у фишки вне боя — статблок."""
        i, data, live = info.get(t["actor"]) or {}, jload(t["data"]), live_of(t, info)
        return (i.get("now") or {}).get("pace") or {"profile": S.from_dict(i.get("speed") or data.get("speed"), data.get("hover")),
                                                    "conds": {c["k"] for c in live.get("conds") or []}, "exh": live.get("exh") or 0}

    def live_of(t, info):
        i = info.get(t["actor"])
        if i is not None:
            return i.get("live") or {}
        return {"dead": bool(jload(t["data"]).get("dead"))}

    # Счёт футов один на поле и панель «Мой ход»: фишка помнит пройденное по полю, combatants.econ — отмеченное в панели и Рывок из окна
    # «Действие». Каждый показывает сумму, пишет только своё: отмена шага на поле и отмена действия боя друг друга не портят.
    def by_hand(t, ctx):
        e = ctx["econ"].get(tkey(t)) or {}
        return {"used": int(e.get("moved") or 0), "dash": int(e.get("dash") or 0), "saddle": int(e.get("saddle") or 0), "mode": e.get("mode") or ""}

    def move_state(t, ctx):
        mv, stamp, e = jload(t["move"]), ctx["stamp"], by_hand(t, ctx)
        same = stamp is not None and [mv.get("c"), mv.get("r"), mv.get("t")] == list(stamp)
        return {"used": max(0, (mv.get("used", 0) if same else 0) + e["used"]), "diag": mv.get("diag", 0) if same else 0,
                "dash": (mv.get("dash", 0) if same else 0) + e["dash"], "dis": mv.get("dis", 0) if same else 0, "mode": mv.get("mode") or e["mode"], "saddle": e["saddle"]}

    def save_move(t, ctx, ms):
        mv, stamp, e = {"v": 1, "mode": ms["mode"]}, ctx["stamp"], by_hand(t, ctx)
        if stamp is not None:
            mv.update(c=stamp[0], r=stamp[1], t=stamp[2], used=ms["used"] - e["used"], diag=ms["diag"], dash=ms["dash"] - e["dash"], dis=ms["dis"])
        get_db().execute("UPDATE vtt_tokens SET move = ? WHERE id = ?", (json.dumps(mv), t["id"]))

    def field_token(cid, key):
        """Фишка участника на поле боя кампании и само поле."""
        db = get_db()
        m = db.execute("SELECT m.* FROM combats b JOIN campaign_maps m ON m.id = b.map_id WHERE b.campaign_id = ?", (cid,)).fetchone()
        t = m and db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor = ? ORDER BY id", (m["id"], key)).fetchone()
        return (m, t) if t else (None, None)

    def field_move(cid, key):
        """Для панели «Мой ход»: сколько фишка прошла по полю в этот ход, Рывки оттуда же и способ передвижения."""
        m, t = field_token(cid, key)
        if t is None:
            return {}
        mv, stamp = jload(t["move"]), context(m)["stamp"]
        same = stamp is not None and [mv.get("c"), mv.get("r"), mv.get("t")] == list(stamp)
        return {"used": mv.get("used", 0) if same else 0, "dash": mv.get("dash", 0) if same else 0, "mode": mv.get("mode") or ""}

    def field_mode(cid, key, mode):
        m, t = field_token(cid, key)
        if t is not None:
            get_db().execute("UPDATE vtt_tokens SET move = ? WHERE id = ?", (json.dumps(dict(jload(t["move"]), mode=mode)), t["id"]))

    a.field_move, a.field_mode = field_move, field_mode

    def budget(t, info, ms):
        """Сколько существо может пройти за ход и чем: расчёт общий с панелью «Мой ход» (speeds.reckon). ways — все способы с остатком, mode — выбранный,
        over — над землёй или под ней: местность, чужие пространства и ловушки не мешают; swim — вода не замедляет; easy — труднопроходимое не замедляет;
        extra — доплата за каждый фут (ползком, «фут за два»); fall — летел и больше не держится в воздухе: почему."""
        p, live = pace_of(t, info), live_of(t, info)
        conds, exh, down = set(p["conds"]), p.get("exh") or 0, bool(live.get("dead") or live.get("down"))
        prone = "prone" in conds
        r = S.reckon(p["profile"], conds - {"prone"}, exh, p.get("marks") or (), ms["dash"], p.get("haste"), p.get("slow"), ms["saddle"], ms["used"], p.get("rage"))
        ways = [{k: m[k] for k in ("k", "name", "icon", "ft", "max", "left", "cost", "hover")} for m in r["modes"] if not m["off"]]
        if prone:                             # плитки — как в «Моём ходе»: сколько пройдёт, когда встанет
            ways = [dict(m, left=max(0, m["max"] - r["spent"] - r["half"]) // m["cost"]) for m in ways]
        if down:
            ways = [dict(m, ft=0, max=0, left=0) for m in ways]
        by, why = {m["k"]: m for m in ways}, next((word for k, word in STOP.items() if k in conds), "")
        reason = "без сознания" if down else why or ("истощение 5" if exh >= 5 else "истощение: скорость вдвое меньше" if exh >= 2 else "") or \
            "; ".join(w for _, w in live.get("spd") or [])
        cur = by.get(ms["mode"]) or next((m for m in ways if m["ft"]), None) or ways[0]
        out = ("повержен" if live.get("dead") else "без сознания") if down and t["elev"] > 0 and ms["mode"] in ("fly", "climb") else ""
        fall = out if out and (live.get("dead") or not (by.get("fly") or {}).get("hover")) else \
            "" if ms["mode"] != "fly" or down or (by.get("fly") or {}).get("hover") else "полёт закончился" if "fly" not in by else "сбили с ног" if prone else \
            (reason or "скорость 0") if not by["fly"]["ft"] else ""
        if fall and prone:                    # уже на земле: дальше — ползком
            cur = by.get("walk") or cur
        return {"half": r["half"], "mode": cur["k"], "modes": [m["k"] for m in ways if m["cost"] == 1], "ways": ways, "speed": cur["ft"], "max": cur["max"], "used": r["spent"],
                "left": max(0, cur["max"] - r["spent"]), "dash": ms["dash"], "dis": bool(ms["dis"]), "diag": ms["diag"], "reason": reason, "prone": prone,
                "stand": 0 if down else r["half"] or cur["ft"] // 2, "over": cur["k"] in OVER, "swim": cur["k"] == "swim" or by.get("swim", {}).get("cost") == 1,
                "easy": r["easy"], "extra": cur["cost"] - 1 + (1 if prone else 0), "fall": fall}

    def air(t, live, ctx):
        """Чем существо держится не на земле — видно всем: fly, swim, climb, burrow или ''. Кто не ходит вовсе (призрак, рыба) — всегда так."""
        sp = jload(t["data"]).get("speed") or {}
        mode = jload(t["move"]).get("mode") or (ctx["econ"].get(tkey(t)) or {}).get("mode") or ("" if sp.get("walk") else next((k for k in S.ORDER if sp.get(k)), ""))
        grounded = live.get("dead") or live.get("down") or any(c["k"] == "prone" for c in live.get("conds") or [])
        return "" if grounded or mode == "walk" else mode

    def level(t, info, ctx):
        up = air(t, live_of(t, info), ctx)
        return up if up in OVER else ""

    def token_extra(d, t, role, info, ctx):
        """Добавляет к виду фишки движение: Мастеру — у всех, игроку — у героев (скорость врагов игроку не сообщается). «Летит» видно всем."""
        up = air(t, live_of(t, info), ctx)
        if up:
            d["air"] = up
        if role != "gm" and d.get("kind") != "pc" and not d.get("own"):
            return
        b = budget(t, info, move_state(t, ctx))
        b["turn"] = ctx["turn"] is not None and tkey(t) in ctx["turns"]
        b["fight"] = ctx["stamp"] is not None
        if role == "gm":
            b["allow"] = bool(jload(t["data"]).get("allow_once"))
        d["mv"] = b
        if up and up != b["mode"]:            # заклинание кончилось — уже не летит
            d.pop("air")

    K.token_extra = token_extra

    # ---------------- местность ----------------
    def zone_rows(mid):
        """Зоны местности поля: {вид: строка vtt_shapes} — на каждый вид одна строка со списком клеток."""
        out = {}
        for r in get_db().execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'zone' AND shape = 'cells' ORDER BY id", (mid,)):
            out.setdefault(jload(r["props"]).get("kind") or "difficult", r)
        return out

    def zone_cells(rows, kind):
        r = rows.get(kind)
        return {tuple(c) for c in jload(r["geom"]).get("cells", [])} if r is not None else set()

    def slow_cells(rows, b):
        """Клетки, которые стоят вдвое: труднопроходимая, вода по колено, лёд; глубокая вода — тем, кто не умеет плавать. Летящему — ни одной."""
        out = set()
        kinds = () if b["over"] else (() if b["easy"] else tuple(k for k in SLOW if k != "water" or b["mode"] != "swim")) + (() if b["swim"] else ("deep",))
        for kind in kinds:
            out |= zone_cells(rows, kind)
        return out

    def zone_hints(rows, cells, b):
        """Подсказки Мастеру о зонах на пути: лёд, обрыв, глубокая вода, переход. Летящего лёд, обрыв и вода не касаются."""
        path, out = {tuple(c) for c in cells[1:]}, []
        if not b["over"] and path & zone_cells(rows, "ice"):
            out.append("скользкий лёд: Ловкость (Акробатика) Сл 10, иначе ничком")
        if not b["over"] and b["mode"] != "climb" and path & zone_cells(rows, "pit"):
            depth = jload(rows["pit"]["props"]).get("depth")
            out.append("обрыв" + (f" {depth} фт." if depth else "") + ": падает?")
        if not b["over"] and not b["swim"] and path & zone_cells(rows, "deep"):
            out.append("глубокая вода: плывёт, фут за фут")
        if cells and tuple(cells[-1]) in zone_cells(rows, "portal"):
            into = next((t for cs, t in K.portal_ways(jload(rows["portal"]["props"]), zone_cells(rows, "portal")) if tuple(cells[-1]) in cs), 0)
            to = get_db().execute("SELECT title FROM campaign_maps WHERE id = ?", (into or 0,)).fetchone()
            out.append("переход" + (f" на поле «{to['title']}»" if to else ""))
        return out

    def zones_view(m, role):
        """Местность в состоянии поля. Игроку и ТВ — только «видна игрокам» и не под туманом (стартовая зона видна и под туманом)."""
        rows, gd, out = zone_rows(m["id"]), gdict(m), {}
        for kind, r in rows.items():
            if kind not in ZONES or (role != "gm" and r["vis"] != "all"):
                continue
            cells = sorted(zone_cells(rows, kind))
            if role != "gm" and kind != "start":
                cells = [x for x in cells if not K.fog_closed_at(m, *G.cell_center(gd, x))]
            if not cells and role != "gm":
                continue
            props = jload(r["props"])
            z = {"cells": [list(x) for x in cells], "vis": r["vis"] if role == "gm" else "all"}
            if kind == "pit" and props.get("depth"):
                z["depth"] = props["depth"]
            if kind == "portal" and role == "gm" and props.get("to"):
                to = get_db().execute("SELECT id, title FROM campaign_maps WHERE id = ? AND campaign_id = ?", (props["to"], m["campaign_id"])).fetchone()
                if to:
                    z.update(to=to["id"], title=to["title"])
            if kind == "portal" and role == "gm":          # куда ведёт каждая лестница
                names = {r2["id"]: r2["title"] for r2 in get_db().execute("SELECT id, title FROM campaign_maps WHERE campaign_id = ? AND kind = 'field'", (m["campaign_id"],))}
                z["ways"] = [{"cells": [list(x) for x in sorted(cs)], "to": to, "title": names[to]} for cs, to in K.portal_ways(props, cells) if to in names]
            out[kind] = z
        d = out.get("difficult") or {"cells": [], "vis": "all"}
        return {"cells": d["cells"], "vis": d["vis"], "zones": out}

    def shapes_stamp(mid):
        r = get_db().execute("SELECT COUNT(*), COALESCE(MAX(rev), 0) FROM vtt_shapes WHERE map_id = ?", (mid,)).fetchone()
        return f"{r[0]}:{r[1]}:{K.wall_stamp(mid)}"          # местность, комнаты и стены — одна отметка «перечитать разметку»

    # ---------------- линейки и заявки ----------------
    def rulers_stamp(mid):
        r = get_db().execute("SELECT COUNT(*), COALESCE(MAX(updated_at), 0) FROM vtt_rulers WHERE map_id = ?", (mid,)).fetchone()
        return f"{r[0]}:{int(r[1] * 1000)}"

    def rulers_view(mid, role, uid):
        out, t = [], time.time()
        for r in get_db().execute("SELECT * FROM vtt_rulers WHERE map_id = ? ORDER BY id", (mid,)):
            mine = r["user_id"] == uid and role != "tv"
            if not (r["share"] or mine) or (not r["pin"] and t - r["updated_at"] > RULER_TTL):
                continue
            out.append({"id": r["id"], "pts": jload(r["pts"], []), "pin": bool(r["pin"]), "share": bool(r["share"]), "who": r["who"], "mine": mine,
                        "c": (r["user_id"] or 0) % 8, "age": round(t - r["updated_at"], 2)})
        return out

    def requests_view(m, role, uid):
        out, db = [], get_db()
        for r in db.execute("SELECT * FROM vtt_requests WHERE map_id = ? AND status = 'wait' AND kind != 'aoo' AND created_at > ? ORDER BY id", (m["id"], time.time() - REQ_TTL)):
            d = jload(r["data"])
            t = db.execute("SELECT * FROM vtt_tokens WHERE id = ? AND map_id = ?", (r["token_id"], m["id"])).fetchone()
            if t is None or t["rev"] != d.get("base") or not K.visible(t, m, role):
                continue                      # фишку уже сдвинули (или её не видно) — заявка сгорела
            if r["kind"] == "door" and role != "gm":       # «пробует запертую дверь» — только Мастеру
                continue
            out.append({"id": r["id"], "token": r["token_id"], "x": d["x"], "y": d["y"], "ft": d.get("ft", 0), "who": d.get("who", ""),
                        "mine": r["user_id"] == uid and role == "pl", **({"door": d.get("wall")} if r["kind"] == "door" else {})})
        return out

    def stamps(m):
        return {"sr": shapes_stamp(m["id"]), "rl": rulers_stamp(m["id"])}

    K.play_stamps = stamps

    def extras(out, m, c, role, uid, args, full):
        """Дополняет состояние поля: местность (когда изменилась), линейки, заявки на ход."""
        st = stamps(m)
        out.update(st)
        if full or args.get("sr") != st["sr"] or "fog" in out:
            out["terrain"] = zones_view(m, role)
            K.wall_view(out, m, role)
            K.sound_view(out, m, role)
        since = args.get("_since")
        if role == "gm" and not full and since is not None:        # подсказки о чужих ходах: лёд, обрыв, запертая дверь
            rows = get_db().execute("SELECT label FROM vtt_ops WHERE map_id = ? AND id > ? AND ((kind = 'move' AND user_id != ?) OR kind IN ('burn', 'note')) AND label LIKE '%⚠%' ORDER BY id LIMIT 5",
                                    (m["id"], since, uid)).fetchall()
            if rows:
                out["alerts"] = [r["label"] for r in rows]
        out["rulers"] = rulers_view(m["id"], role, uid)
        out["requests"] = requests_view(m, role, uid)
        out["aoo"] = K.aoo_view(m, c, role, uid)

    K.play_extras = extras

    def rules_view(c, m):
        r = dict(DEFAULTS, **{k: v for k, v in K.vtt_rules(c).items() if k in DEFAULTS})
        return {"diag": r["diag"], "dd": r["dd"], "moves": r["player_moves"], "ruler_gm": bool(r["ruler_gm_share"]), "ruler_pl": bool(r["ruler_pl_share"]),
                "doors": bool(r["doors_players"]), "aoe": r["aoe_rule"] if r.get("aoe_rule") in ("half", "any", "center") else "half", "aoo": r["aoo"], "reach": bool(r["reach"])}

    K.play_rules = rules_view

    def rules_full(c):
        return dict(DEFAULTS, **K.vtt_rules(c))

    # ---------------- кто может двигать ----------------
    def cannot_move(t, m, c, ctx, info, uid):
        """Почему игрок не может сдвинуть фишку: (код, текст) или None."""
        kind = t["actor"].partition(":")[0]
        i, up = info.get(t["actor"]) or {}, K.steered_by(t)          # up — всадник: скакуна ведёт его игрок, в его же ход
        owns = kind in ("pc", "en", "npc") and i.get("owner") is not None and i["owner"] == uid       # en с владельцем — спутник героя, npc — напарник
        owns = owns or up is not None and (info.get(up["actor"]) or {}).get("owner") == uid
        if not owns and uid not in (jload(t["data"]).get("controllers") or []):
            return "foreign", "Это не ваша фишка."
        if rules_full(c)["player_moves"] == "gm":
            return "gm_only", "Фишки двигает Мастер. Скажите ему, куда идёте."
        if not a.players_can_act(c):
            return "frozen", "Сессия не идёт или Мастер не включил «Игроки сами вносят данные», поэтому фишки двигает Мастер."
        if ctx["pause"]:
            return "pause", "Мастер поставил паузу. Фишки пока не двигаются."
        live = live_of(t, info)
        if live.get("dead") or live.get("down"):
            return "down", "Герой без сознания, фишка не двигается." if kind == "pc" else "Существо повержено, фишка не двигается."
        if ctx["stamp"] is not None and not any(tkey(x) in ctx["turns"] or jload(x["data"]).get("allow_once") for x in (t, up) if x is not None):
            hid = a.hidden_combatants(m["campaign_id"])
            who = "" if ctx.get("cb") in hid else ctx["name"]
            return "turn", (f"Сейчас ход: {who}." if who else "Сейчас не ваш ход.")
        return None

    K.cannot_move = cannot_move

    def others(m, t, info, role):
        """Другие существа на поле, которых видит тот, кто ходит: [(фишка, клетки пространства)]. Павшие места не занимают."""
        g, out, pair = gdict(m), [], K.shares(t)
        for o in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND id != ?", (m["id"], t["id"])):
            if o["id"] in pair or o["actor"].startswith("obj:") or live_of(o, info).get("dead") or not K.visible(o, m, "pl" if role != "gm" else "gm"):
                continue
            out.append((o, set(G.space_cells(g, o["x"], o["y"], o["size"]))))
        return out

    K.others = others

    def hostile(x, y):
        return x["side"] != y["side"] and "neutral" not in (x["side"], y["side"])

    def plan(m, c, t, pts, info, ctx, role, b, jump=False):
        """Путь фишки по точкам: клетки, стоимость по правилам и что мешает (занято, сквозь врага). b — её движение (budget)."""
        g, r = gdict(m), rules_full(c)
        cells = G.path_cells(g, pts)
        occ = others(m, t, info, role)
        zrows, lift = zone_rows(m["id"]), b["mode"] if b["over"] else ""
        hard = slow_cells(zrows, b)
        apart = {o["id"] for o, _ in occ if K.up(g, t, o)}                        # выше или ниже: не мешают и места не занимают
        near = [(o, sp) for o, sp in occ if level(o, info, ctx) == lift and o["id"] not in apart]          # кто на той же высоте: над стоящими летят свободно
        for o, sp in near if not b["easy"] else ():
            hard |= sp
        offs = G.space_offs(g, t["x"], t["y"], t["size"])
        wall = K.wall_block(m, g, cells, offs)              # стена или закрытая дверь на пути
        if not b["over"] and not b["easy"]:
            hard |= K.wall_low(m, g, cells, offs)           # низкая преграда: шаг через неё — как по труднопроходимой
        ms = move_state(t, ctx)
        cost = G.path_cost(g, cells, diag=r["diag"], dd=r["dd"], used_diag=ms["diag"], difficult=hard, extra=b["extra"])
        end = set(G.space_cells(g, pts[-1][0], pts[-1][1], t["size"]))
        taken = next((o for o, sp in occ if sp & end and o["id"] not in apart), None)
        blocked, through, way = None, [], None
        here = set(G.space_cells(g, t["x"], t["y"], t["size"]))          # уже внутри его места (остановился там ради ответа) — выйти можно
        for n, cell in enumerate(cells[1:], 2):
            for o, sp in near:
                if cell in sp and hostile(t, o) and not here & sp and abs(SIZE_RANK.get(t["size"], 2) - SIZE_RANK.get(o["size"], 2)) < 2:
                    way = K.pass_marks(m, t) if way is None else way          # пробежал сквозь или кувырок удался (turntables/stunts.py)
                    if o["actor"] in way:
                        through.append(o["actor"])
                    elif n < len(cells):
                        blocked = o
        trap, hints = K.trap_on_path(m, cells), zone_hints(zrows, cells, b) + K.zone_hints(m, cells, t, jump)
        if trap is not None and b["over"]:                  # пролетел над ловушкой или прошёл под ней: сама не срабатывает, Мастер знает
            hints.append(f"ловушка «{jload(trap[1]['props']).get('name', '')}» " + ("внизу: пролетает над ней" if b["mode"] == "fly" else "наверху: проходит под ней"))
            trap = None
        return {"cells": cells, "cost": cost, "taken": taken, "blocked": blocked, "ms": ms, "wall": wall, "hints": hints, "trap": trap, "through": list(dict.fromkeys(through))}

    def points(f, t, x, y):
        try:
            raw = json.loads(f.get("path") or "[]")[:MAX_PATH]
            mid_pts = [(float(p[0]), float(p[1])) for p in raw]
        except (ValueError, TypeError, IndexError):
            mid_pts = []
        return [(t["x"], t["y"])] + mid_pts + [(x, y)]

    def move(m, c, role, f=None, uid=None, skip=()):
        """Ход фишки. f, uid, skip — продолжение прерванного хода (turntables/vtt_aoo.py): остаток пути, чей ход, кто уже ответил; тогда → итог или отказ."""
        inner = f is not None
        db, f, uid = get_db(), f if inner else request.form, uid if inner else a.current_user()["id"]
        since = f.get("since", type=int)
        try:
            to = {int(k): (float(v[0]), float(v[1])) for k, v in json.loads(f.get("to") or "{}").items()}
        except (ValueError, TypeError, IndexError):
            return K.fail("Не удалось прочитать новое место.")
        led, to = set(to), K.saddle_to(m, to)          # тянут всадника — едет скакун (turntables/vtt_mount.py)
        rows = K.token_rows(m["id"], list(to))
        to = {i: v for i, v in to.items() if i in rows and all(abs(z) < 1e7 for z in v)}
        if not to:
            return K.fail("Фишка не найдена. Возможно, её уже убрали.", 409, "gone")
        info = K.actors(m["campaign_id"], role)["info"]
        ctx = context(m)
        g = gdict(m)
        if any(map(K.clings, rows.values())):
            return K.fail("Фишка держится на существе. Сначала «Отпустить» в её карточке.", 409, "cling")
        free = role == "gm" and f.get("free") == "1"
        names = ", ".join(K.token_name(r) for r in list(rows.values())[:3]) + ("…" if len(rows) > 3 else "")
        note, result, sprung, wait = "", {}, None, None
        if role != "gm":
            if len(to) != 1:
                return K.fail("Двигать можно одну свою фишку.", 403, "foreign")
            tid = next(iter(to))
            t = rows[tid]
            if not K.visible(t, m, role):
                return K.fail("Фишка не найдена.", 409, "gone")
            why = cannot_move(t, m, c, ctx, info, uid)
            if why:
                return K.fail(why[1], 403, why[0])
            base = f.get("base", type=int)
            if base is not None and base != t["rev"] and tid in led:
                return {"ok": False, "code": "conflict", "error": "Фишку уже передвинул Мастер.", "x": t["x"], "y": t["y"]}, 409
            x, y = to[tid]
            x, y = G.snap(g, max(0.0, min(m["w"] - .01, x)), max(0.0, min(m["h"] - .01, y)), t["size"])        # игрок — только в пределах картинки
            to[tid] = (x, y)
        counted = None
        primary = next((i for i in to if tkey(rows[i]) in ctx["turns"]), None) if ctx["stamp"] is not None else None
        if role != "gm":
            primary = tid
        elif primary is None and len(to) == 1:          # Мастер тянет одну фишку: путь всё равно считаем — для подсказок «стена», «лёд», «обрыв»
            primary = next(iter(to))
        if primary is not None:
            t = K.saddle_side(rows[primary])
            b0 = budget(t, info, move_state(t, ctx))
            p = plan(m, c, t, points(f, t, *to[primary]) if len(to) == 1 else [(t["x"], t["y"]), to[primary]], info, ctx, role, b0, free)
            goal, way = to.get(primary), p["cells"]          # куда вели: ловушка или удар вслед могут остановить раньше
            if role != "gm" and p["trap"] is not None and p["wall"] is None:          # ловушка на пути игрока: фишка встаёт на её клетке
                i, trap = p["trap"]
                if jload(trap["props"]).get("stop", True) and i < len(p["cells"]) - 1:
                    stop = G.cell_center(g, p["cells"][i])
                    to[tid] = G.snap(g, stop[0], stop[1], t["size"])
                    p = plan(m, c, t, [(t["x"], t["y"])] + [G.cell_center(g, cc) for cc in p["cells"][1:i + 1]], info, ctx, role, b0)
                sprung = trap
            elif role == "gm" and p["trap"] is not None:
                p["hints"] = p["hints"] + [f"ловушка «{jload(p['trap'][1]['props']).get('name', '')}» на пути: сработала?"]
            ft, my_turn = p["cost"]["ft"], ctx["stamp"] is not None and tkey(t) in ctx["turns"]
            # атаки по возможности: фишка идёт своим движением в бою, без «Отхода» — у кого она выходит из досягаемости
            aoo = K.aoo_on_path(m, c, t, p["cells"], info, role) if (my_turn and not free and not p["ms"]["dis"]) else []
            behind = K.marked_on_path(m, t, p["cells"], info) if (my_turn and not free and not p["ms"]["dis"]) else []       # «Пометка»
            if skip:                             # продолжение: эти уже ответили
                old = K.token_rows(m["id"], list(skip)).values()
                aoo, behind = [x for x in aoo if x[0] not in {K.token_name(o) for o in old}], [b for b in behind if b[0] not in {o["actor"] for o in old}]
            if behind:
                aoo = [x for x in aoo if x[0] not in {b[2] for b in behind}]
                if role == "gm" and f.get("mark") == "dis":          # «Это Отход»: до конца хода больше не спрашиваем
                    p["ms"]["dis"], behind = 1, []
                elif role == "gm" and f.get("mark") != "go":
                    return {"ok": False, "code": "mark", "who": [b[1] for b in behind], "error": "Удар вслед помеченному."}, 409
            if my_turn and not free and len(to) == 1:          # фишка встанет на краю досягаемости и подождёт ответа
                wait = K.aoo_stop(m, c, t, p["cells"], info, {b[0] for b in behind}, skip, dis=bool(p["ms"]["dis"]))
            if role != "gm":
                if p["taken"] is not None:
                    return K.fail(f"Клетка занята: {K.token_name(p['taken'])}.", 409, "occupied")
                if p["blocked"] is not None:
                    return K.fail(f"Сквозь врага не пройти: {K.token_name(p['blocked'])}." + K.pass_hint(c), 409, "blocked")
                if p["wall"] is not None:
                    w = p["wall"][1]
                    return K.fail("Дверь закрыта. Чтобы открыть, коснитесь значка двери." if w["kind"] == "door" else "Путь упирается в преграду, так не пройти.", 409, "wall")
                if my_turn and ft > b0["left"]:
                    return K.fail(f"Не хватает движения: нужно {ft} фт., осталось {b0['left']}" + (f" ({b0['reason']})" if b0["reason"] and not b0["max"] else "") + ".", 409, "speed")
                if rules_full(c)["player_moves"] == "request":
                    db.execute("DELETE FROM vtt_requests WHERE map_id = ? AND token_id = ? AND status = 'wait'", (m["id"], tid))
                    who = (info.get(t["actor"]) or {}).get("name") or K.token_name(t)
                    rid = db.execute("INSERT INTO vtt_requests (map_id, user_id, token_id, kind, data, created_at) VALUES (?, ?, ?, 'move', ?, ?)",
                                     (m["id"], uid, tid, json.dumps({"x": to[tid][0], "y": to[tid][1], "path": [list(q) for q in points(f, t, *to[tid])[1:-1]],
                                                                    "ft": ft, "base": t["rev"], "who": who}, ensure_ascii=False), time.time())).lastrowid
                    K.write_op(m, "req", [], label="")
                    return K.done(m, c, since, request=rid)          # по заявке ловушка не срабатывает сама: ход ещё не сделан
            if wait:
                i, who = wait
                rest = [list(G.cell_center(g, cc)) for cc in way[i + 1:-1]]
                to[primary] = G.snap(g, *G.cell_center(g, p["cells"][i]), t["size"]) if i else (t["x"], t["y"])
                leg = [(t["x"], t["y"])] + [G.cell_center(g, cc) for cc in p["cells"][1:i + 1]]
                p, sprung = plan(m, c, t, leg, info, ctx, role, b0), None
                ft = p["cost"]["ft"]
                aoo, behind = K.aoo_on_path(m, c, t, p["cells"], info, role), K.marked_on_path(m, t, p["cells"], info)
            if my_turn and not free:
                ms = p["ms"]
                ms["used"], ms["diag"], ms["mode"] = ms["used"] + ft, p["cost"]["diag"], b0["mode"]
                save_move(t, ctx, ms)
                counted = ft
                over = b0["used"] + ft - b0["max"]
                result = {"ft": ft, "left": max(0, -over), "over": max(0, over)}
                note = f" ({ft} фт.)"
            elif len(to) == 1:
                result = {"ft": ft}
            if wait:
                result["wait"] = [K.token_name(o) for o, _ in who]
            if aoo and (role == "gm" or rules_full(c)["player_moves"] != "request"):
                shown = [n for n, vis in aoo if vis or role == "gm"]
                if shown:
                    result["aoo"] = shown
                note += " ⚠ уходит из досягаемости: " + ", ".join(n for n, _ in aoo) + " — атака по возможности (реакция)"
            if behind:
                result["behind"] = [b[1] for b in behind]
                for b in behind:
                    a.mark_ask(m["campaign_id"], b[0], t["actor"])
            if role == "gm" and p["wall"] is not None and not free:
                result["wall"] = "дверь" if p["wall"][1]["kind"] in ("door", "secret") else "стену"
            if p["hints"]:                 # подсказки — Мастеру: игроку о скрытой яме знать незачем
                if role == "gm":
                    result["hints"] = p["hints"]
                note += " ⚠ " + "; ".join(p["hints"])
            if role != "gm" and jload(t["data"]).get("allow_once"):
                data = jload(t["data"])
                data.pop("allow_once", None)
                db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), t["id"]))
        if role == "gm" and f.get("force") != "1" and any(rows[i]["locked"] for i in to):
            return K.fail("Фишка заперта. Снимите замок в её меню.", 409, "locked")
        solo, ride = len(to) == 1, K.saddle_ride(m, to)          # всадники едут с ними, той же записью
        for i, r in ride.items():
            rows[r["id"]], to[r["id"]] = r, to[i]
            if role != "gm" and jload(r["data"]).get("allow_once"):
                db.execute("UPDATE vtt_tokens SET data = ? WHERE id = ?", (json.dumps({k: v for k, v in jload(r["data"]).items() if k != "allow_once"}, ensure_ascii=False), r["id"]))
        if ride and free and ctx["stamp"] is not None:          # сдвинули в бою не своим ходом: удержится ли в седле
            result["saddle"] = [{"id": r["id"], "name": K.token_name(r)} for r in ride.values()]
        for r, i in K.saddle_hold(m, to):               # кто держится на этом враге, едет с ним
            rows[r["id"]], to[r["id"]] = r, to[i]
        along = {primary, (ride.get(primary) or {}).get("id")}
        for i, (x, y) in to.items():
            x, y = K.clamp_xy(m, x, y)
            db.execute("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (x, y, i))
            if not free:                    # фонарь с лучом светит туда, куда идут
                K.light_turn(rows[i], [G.cell_center(g, cc) for cc in p["cells"]] if primary is not None and i in along else [(rows[i]["x"], rows[i]["y"]), (x, y)])
        db.execute(f"DELETE FROM vtt_requests WHERE map_id = ? AND status = 'wait' AND token_id IN ({','.join('?' * len(to))})", (m["id"], *to))
        before, after = {i: rows[i] for i in to}, K.token_rows(m["id"], list(to))
        if sprung is not None:              # ловушка сработала: она в той же записи, что и ход, — отмена хода взведёт её снова
            tb, ta, text = K.trap_spring(m, sprung, names)
            before.update(tb)
            after.update(ta)
            note += " ⚠ " + text
            result["trap"] = jload(sprung["props"]).get("name") or "Ловушка"
        if wait and wait[0] == 0:           # уже на краю: с места фишка не сошла
            K.write_op(m, "req", [primary], label="")
            K.aoo_hold(m, c, primary, who, rest, goal, uid, role, info, skip)
            return result if inner else K.done(m, c, since, move=result)
        # вошли в зону или прошли по ней: просьбы о спасброске в той же записи, что и ход
        zk, zones = K.zone_enter(m, c, [(rows[i], p["cells"] if primary is not None and i in along else G.path_cells(g, [(rows[i]["x"], rows[i]["y"]), (after[i]["x"], after[i]["y"])])) for i in to if i in after], jump=free)
        before.update(zk)
        after.update(zk)
        if zones:
            result["zones"] = zones
            note += " ⚠ зона: " + ", ".join(dict.fromkeys(z["name"] for z in zones))
        if primary is not None and p["through"] and not free:          # прошёл сквозь врага: путь открывали один раз
            log = K.pass_use(m, rows[primary], p["through"])
            if log:
                before[f"g{log}"], after[f"g{log}"] = "undo", "redo"
        rev = K.write_op(m, "move", list(to), before, after, f"{names}: перемещение{note}")
        if primary is not None and not free and K.leads(rows[primary]):          # шёл через комнаты — открылись все, где прошёл
            K.room_enter(m, [G.cell_center(g, cc) for cc in p["cells"]])
        if inner:                           # фишку повёл дальше опрос поля: в истории — ход того, кто её двигал
            db.execute("UPDATE vtt_ops SET user_id = ? WHERE id = ?", (uid, rev))
        if wait:
            K.aoo_hold(m, c, primary, who, rest, goal, uid, role, info, skip)
        for i in along - {None} if solo and primary in to else ():
            K.way_keep(i, rev, points(f, rows[primary], *to[primary]) if sprung is None else [(rows[primary]["x"], rows[primary]["y"])] + [G.cell_center(g, cc) for cc in p["cells"][1:-1]] + [to[primary]])
        return result if inner else K.done(m, c, since, move=result)

    K.walk = move

    # ---------------- Рывок, Отход, «Встать», «Упасть ничком», способ передвижения ----------------
    def subject(t, m, snap=None):
        """Трекер существа за фишкой: (state, ctx, save, snapshot, gm_only) или None (у существа вне боя трекера нет).
        snap — общий снимок, когда одним действием задевают нескольких (turntables/vtt_many.py)."""
        db, cid = get_db(), m["campaign_id"]
        kind, _, ref = t["actor"].partition(":")
        if kind == "pc":
            chars = a.load_characters("c.id = ? AND c.campaign_id = ?", (int(ref), cid))
            if not chars:
                return None
            snap = (snap or a.Snapshot()).char(chars[0]["id"])
            st = a.load_char_state(chars[0]["id"])
            return st, a.char_ctx(chars[0]), (lambda: a.save_char_state(chars[0]["id"], st)), snap, False
        if kind in ("npc", "en"):
            cb = db.execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
            row = None
            if cb and kind == "en":
                row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (int(ref), cb["id"])).fetchone()
            elif cb:
                row = db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'npc' AND ref_id = ?", (cb["id"], int(ref))).fetchone()
            if row is None and kind == "npc":
                n = db.execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (int(ref), cid)).fetchone()
                if n is None:
                    return None
                snap = (snap or a.Snapshot()).npc(n["id"])
                st = a.load_npc_state(n["id"])
                return st, a.npc_ctx(n), (lambda: a.save_npc_state(n["id"], st)), snap, True
            if row is None:
                return None
            snap = (snap or a.Snapshot()).combat(cid)
            chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,))}
            names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
            sub = a.combatant_subject(row, chars, names, snap)
            return (sub[0], sub[1], sub[2], snap, sub[3]) if sub else None
        return None

    def set_prone(t, m, on):
        sub = subject(t, m)
        if sub is None:
            return False
        st, sctx, save, snap, gm_only = sub
        notes = []
        conds = [(x["key"], x["rounds"]) for x in st["conditions"] if x["key"] != "prone"] + ([("prone", None)] if on else [])
        a.tracker.set_effects(st, sctx, conds, None, notes)
        save()
        a.log_event(m["campaign_id"], notes, kind="track", gm_only=gm_only, undo=snap.dump())
        return True

    def act(m, c, role, what):
        db, f, uid = get_db(), request.form, a.current_user()["id"]
        try:
            tid = int(json.loads(f.get("ids") or "[]")[0])
        except (ValueError, TypeError, IndexError):
            return K.fail("Не выбрана фишка.")
        t = K.token_rows(m["id"], [tid]).get(tid)
        if t is None or not K.visible(t, m, role):
            return K.fail("Фишка не найдена.", 409, "gone")
        info, ctx = K.actors(m["campaign_id"], role)["info"], context(m)
        if role != "gm":
            why = cannot_move(t, m, c, ctx, info, uid)
            if why:
                return K.fail(why[1], 403, why[0])
        my_turn = ctx["stamp"] is not None and tkey(t) in ctx["turns"]
        ms = move_state(t, ctx)
        b = budget(t, info, ms)
        name, label = (info.get(t["actor"]) or {}).get("name") or K.token_name(t), ""
        before = {tid: t}
        if what in ("dash", "disengage"):
            if not my_turn:
                return K.fail("Рывок и Отход доступны только в свой ход в бою.", 409, "turn")
            if what == "dash":
                ms["dash"] += 1
                label = f"{name}: Рывок, ещё {b['speed']} фт."
            else:
                ms["dis"] = 1
                label = f"{name}: Отход, без атак по возможности в этом ходу"
            save_move(t, ctx, ms)
        elif what == "mode":
            if f.get("mode") not in {x["k"] for x in b["ways"]}:
                return K.fail("У существа нет такого способа передвижения.")
            ms["mode"] = f.get("mode")
            save_move(t, ctx, ms)
            label = f"{name}: движется {MODES[ms['mode']]}"
        elif what == "stand":
            if not b["prone"]:
                return K.fail("Существо не сбито с ног.", 409, "state")
            cost = b["stand"]
            if ms["mode"] == "fly" and b["mode"] != "fly":        # упал и встаёт уже на земле
                ms["mode"] = "walk"
                if not my_turn:
                    save_move(t, ctx, ms)
            if my_turn:
                if not b["speed"]:
                    return K.fail(f"Встать нельзя: скорость 0 ({b['reason'] or 'нет движения'}).", 409, "speed")
                if cost > b["left"] and role != "gm":
                    return K.fail(f"Чтобы встать, нужно {cost} фт., а осталось {b['left']}.", 409, "speed")
                ms["used"] += cost
                save_move(t, ctx, ms)
            if not set_prone(t, m, False):
                return K.fail("У этого существа нет трекера состояний.", 409, "state")
            label = f"{name}: встаёт" + (f" ({cost} фт.)" if my_turn else "")
        elif what == "prone":
            if b["prone"]:
                return K.fail("Существо уже сбито с ног.", 409, "state")
            if not set_prone(t, m, True):
                return K.fail("У этого существа нет трекера состояний.", 409, "state")
            label = f"{name}: падает ничком"
            if b["mode"] == "fly" and not t["elev"] and not any(x["k"] == "fly" and x["hover"] for x in b["ways"]):          # с высоты — «падает» (vtt_high.py)
                ms["mode"] = "walk"
                save_move(t, ctx, ms)
                label += " на землю"
                K.write_op(m, "note", [], label=f"{name}: ⚠ летел и упал. Падение — 1к6 дробящего за каждые 10 фт.")
        K.write_op(m, "edit", [tid], before, K.token_rows(m["id"], [tid]), label)
        return K.done(m, c, f.get("since", type=int))

    def play(m, c, role, what):
        if role == "tv":
            abort(403)
        return move(m, c, role) if what == "move" else act(m, c, role, what)

    K.play = play
    K.PLAY_ACTIONS = ("move", "dash", "disengage", "stand", "prone", "mode")
    K.budget, K.move_state, K.save_move, K.tkey, K.subject, K.set_prone = budget, move_state, save_move, tkey, subject, set_prone
    K.zone_rows, K.slow_cells, K.on_level, K.hostile = zone_rows, slow_cells, level, hostile

    def enter(m, c):
        """Стартовая зона (3.27): игрок сам ставит фишку своего героя, если её ещё нет на этом поле."""
        db, f, uid = get_db(), request.form, a.current_user()["id"]
        if not a.players_can_act(c):
            return K.fail("Сессия не идёт или Мастер не включил «Игроки сами вносят данные», поэтому фишки ставит Мастер.", 403, "frozen")
        if jload(m["settings"]).get("pause"):
            return K.fail("Мастер поставил паузу. Фишки пока не двигаются.", 403, "pause")
        x, y = f.get("x", type=float), f.get("y", type=float)
        if x is None or y is None or not (0 <= x < m["w"] and 0 <= y < m["h"]):
            return K.fail("Не удалось определить место на поле.")
        g = gdict(m)
        cell = G.cell_of(g, x, y)
        if cell not in zone_cells(zone_rows(m["id"]), "start"):
            return K.fail("Свою фишку можно поставить только в стартовую зону.", 409, "zone")
        chars = db.execute("SELECT id, name FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' ORDER BY id", (c["id"], uid)).fetchall()
        here = {t["actor"] for t in db.execute("SELECT actor FROM vtt_tokens WHERE map_id = ?", (m["id"],))}
        ch = next((r for r in chars if f"pc:{r['id']}" not in here and (f.get("char", type=int) in (None, r["id"]))), None)
        if ch is None:
            return K.fail("Фишка вашего героя уже стоит на этом поле." if chars else "У вас нет героя в этой кампании.", 409, "state")
        for o in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (m["id"],)):
            if not o["actor"].startswith("obj:") and cell in G.space_cells(g, o["x"], o["y"], o["size"]):
                return K.fail("Клетка занята, выберите другую.", 409, "occupied")
        cx, cy = G.cell_center(g, cell)
        made = K.add_tokens(m, c, [("pc", ch["id"], 1)], cx, cy)
        if not made:
            return K.fail("Не получилось поставить фишку.", 409, "state")
        return K.done(m, c, f.get("since", type=int), ids=made)

    K.enter = enter

    def player_can_undo(m, uid):
        """Игрок отменяет только свой последний шаг, пока после него на поле ничего не менялось."""
        o = get_db().execute("SELECT * FROM vtt_ops WHERE map_id = ? AND kind IN ('add','move','edit','del') AND undone = 0 ORDER BY id DESC LIMIT 1", (m["id"],)).fetchone()
        return o is not None and o["kind"] == "move" and o["user_id"] == uid

    K.player_can_undo = player_can_undo

    # ---------------- маршруты: заявки, линейки, местность ----------------
    @app.route("/map/<int:mid>/request", methods=["POST"])
    @a.login_required
    def vtt_request(mid):
        m, c, role = K.get_field(mid)
        db, f, uid = get_db(), request.form, a.current_user()["id"]
        r = db.execute("SELECT * FROM vtt_requests WHERE id = ? AND map_id = ? AND status = 'wait' AND kind != 'aoo'", (f.get("id", type=int), mid)).fetchone()
        if r is None:
            return K.fail("Заявка уже неактуальна.", 409, "gone")
        act_ = f.get("action")
        if r["kind"] == "door":
            if role != "gm" or act_ not in ("ok", "no"):
                abort(403)
            return K.door_request(m, c, r, act_)
        if act_ == "cancel" and role == "pl" and r["user_id"] == uid:
            db.execute("UPDATE vtt_requests SET status = 'no' WHERE id = ?", (r["id"],))
        elif role != "gm":
            abort(403)
        elif act_ == "no":
            db.execute("UPDATE vtt_requests SET status = 'no' WHERE id = ?", (r["id"],))
        elif act_ == "ok":
            d = jload(r["data"])
            t = K.token_rows(mid, [r["token_id"]]).get(r["token_id"])
            if t is None or t["rev"] != d.get("base"):
                db.execute("UPDATE vtt_requests SET status = 'no' WHERE id = ?", (r["id"],))
                db.commit()
                return K.fail("Фишку уже передвинули, заявка сгорела.", 409, "gone")
            info, ctx = K.actors(m["campaign_id"], "gm")["info"], context(m)
            b0 = budget(t, info, move_state(t, ctx))
            p = plan(m, c, t, [(t["x"], t["y"])] + [tuple(q) for q in d.get("path", [])] + [(d["x"], d["y"])], info, ctx, "gm", b0)
            if ctx["stamp"] is not None and tkey(t) in ctx["turns"] and \
                    K.aoo_stop(m, c, t, p["cells"], info, () if p["ms"]["dis"] else {b[0] for b in K.marked_on_path(m, t, p["cells"], info)}, dis=bool(p["ms"]["dis"])):          # на пути ждут удара вслед
                db.execute("UPDATE vtt_requests SET status = 'ok' WHERE id = ?", (r["id"],))
                move(m, c, "gm", MultiDict({"to": json.dumps({t["id"]: [d["x"], d["y"]]}), "path": json.dumps(d.get("path", [])), "mark": "go"}), r["user_id"])
                return K.done(m, c, f.get("since", type=int))
            note = ""
            if ctx["stamp"] is not None and tkey(t) in ctx["turns"]:
                ms = p["ms"]
                ms["used"], ms["diag"], ms["mode"] = ms["used"] + p["cost"]["ft"], p["cost"]["diag"], b0["mode"]
                save_move(t, ctx, ms)
                note = f" ({p['cost']['ft']} фт.)"
                for b in [] if ms["dis"] else K.marked_on_path(m, t, p["cells"], info):
                    a.mark_ask(m["campaign_id"], b[0], t["actor"])          # «Пометка»: удар вслед
            db.execute("UPDATE vtt_tokens SET x = ?, y = ? WHERE id = ?", (d["x"], d["y"], t["id"]))
            K.light_turn(t, [G.cell_center(K.gdict(m), cc) for cc in p["cells"]])
            db.execute("UPDATE vtt_requests SET status = 'ok' WHERE id = ?", (r["id"],))
            zk, zones = K.zone_enter(m, c, [(t, p["cells"])])
            note += " ⚠ зона: " + ", ".join(dict.fromkeys(z["name"] for z in zones)) if zones else ""
            log = K.pass_use(m, t, p["through"]) if p["through"] else None
            rev = K.write_op(m, "move", [t["id"]], {t["id"]: t, **zk, **({f"g{log}": "undo"} if log else {})}, {**K.token_rows(mid, [t["id"]]), **zk, **({f"g{log}": "redo"} if log else {})}, f"{K.token_name(t)}: перемещение по заявке{note}")
            K.way_keep(t["id"], rev, [(t["x"], t["y"])] + [tuple(q) for q in d.get("path", [])] + [(d["x"], d["y"])])
            return K.done(m, c, f.get("since", type=int))
        else:
            return K.fail("Неизвестное действие.")
        K.write_op(m, "req", [], label="")
        return K.done(m, c, f.get("since", type=int))

    @app.route("/map/<int:mid>/ruler", methods=["POST"])
    @a.login_required
    def vtt_ruler(mid):
        m, c, role = K.get_field(mid)
        if role == "tv":
            abort(403)
        db, f, u = get_db(), request.form, a.current_user()
        act_ = f.get("action", "set")
        if act_ == "clear":
            rid = f.get("id", type=int)
            if rid:
                db.execute("DELETE FROM vtt_rulers WHERE id = ? AND map_id = ?" + ("" if role == "gm" else " AND user_id = ?"), (rid, mid) + (() if role == "gm" else (u["id"],)))
            else:
                db.execute("DELETE FROM vtt_rulers WHERE map_id = ? AND user_id = ?" + ("" if f.get("all") == "1" else " AND pin = 0"), (mid, u["id"]))
            db.execute("INSERT INTO vtt_rulers (map_id, user_id, pts, updated_at) VALUES (?, NULL, '[]', ?)", (mid, time.time()))      # метка «линейки изменились»
            db.execute("DELETE FROM vtt_rulers WHERE map_id = ? AND user_id IS NULL AND id < (SELECT MAX(id) FROM vtt_rulers WHERE map_id = ? AND user_id IS NULL)", (mid, mid))
            db.commit()
            return {"ok": True, "rulers": rulers_view(mid, role, u["id"]), "rl": rulers_stamp(mid)}
        try:
            pts = [[round(float(p[0]), 1), round(float(p[1]), 1)] for p in json.loads(f.get("pts") or "[]")][:24]
        except (ValueError, TypeError, IndexError):
            pts = []
        if len(pts) < 2 or any(not (-1e6 < v < 1e6) for p in pts for v in p):
            return K.fail("Линейке нужны хотя бы две точки.")
        pin, share = f.get("pin") == "1", f.get("share") == "1"
        who = "Мастер"
        if role != "gm":
            r = db.execute("SELECT name FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' AND veiled = 0 AND joined = 1 ORDER BY id", (c["id"], u["id"])).fetchone()
            who = r["name"] if r else u["username"]
        db.execute("DELETE FROM vtt_rulers WHERE map_id = ? AND (updated_at < ? AND pin = 0 OR user_id IS NULL)", (mid, time.time() - 60))
        if pin:
            if db.execute("SELECT COUNT(*) FROM vtt_rulers WHERE map_id = ? AND user_id = ? AND pin = 1", (mid, u["id"])).fetchone()[0] >= MAX_PINS:
                return K.fail("Слишком много закреплённых линеек, уберите лишние.", 409, "many")
            db.execute("DELETE FROM vtt_rulers WHERE map_id = ? AND user_id = ? AND pin = 0", (mid, u["id"]))
            db.execute("INSERT INTO vtt_rulers (map_id, user_id, pts, pin, share, who, updated_at) VALUES (?, ?, ?, 1, ?, ?, ?)",
                       (mid, u["id"], json.dumps(pts), int(share), who, time.time()))
        else:
            old = db.execute("SELECT id FROM vtt_rulers WHERE map_id = ? AND user_id = ? AND pin = 0", (mid, u["id"])).fetchone()
            if old:
                db.execute("UPDATE vtt_rulers SET pts = ?, share = ?, who = ?, updated_at = ? WHERE id = ?", (json.dumps(pts), int(share), who, time.time(), old["id"]))
            else:
                db.execute("INSERT INTO vtt_rulers (map_id, user_id, pts, pin, share, who, updated_at) VALUES (?, ?, ?, 0, ?, ?, ?)",
                           (mid, u["id"], json.dumps(pts), int(share), who, time.time()))
        db.commit()
        return {"ok": True, "rulers": rulers_view(mid, role, u["id"]), "rl": rulers_stamp(mid)}

    @app.route("/map/<int:mid>/shape", methods=["POST"])
    @a.admin_required
    def vtt_shape(mid):
        m, c = K.gm_field(mid)
        db, f = get_db(), request.form
        act_ = f.get("action")
        if act_ != "terrain":
            return K.fail("Неизвестное действие.")
        kind = f.get("kind") or "difficult"
        if kind not in ZONES:
            return K.fail("Неизвестный вид местности.")
        row = zone_rows(mid).get(kind)
        cells = set(tuple(x) for x in jload(row["geom"]).get("cells", [])) if row is not None else set()
        was = len(cells)

        def read(name):
            try:
                return {(int(p[0]), int(p[1])) for p in json.loads(f.get(name) or "[]") if abs(int(p[0])) < 5000 and abs(int(p[1])) < 5000}
            except (ValueError, TypeError, IndexError):
                return set()
        cells = (cells | read("add")) - read("remove")
        if f.get("clear") == "1":
            cells = set()
        if len(cells) > MAX_TERRAIN:
            return K.fail(f"Слишком много закрашенных клеток (больше {MAX_TERRAIN}).", 409, "many")
        vis = f.get("vis") if f.get("vis") in ("all", "gm") else (row["vis"] if row is not None else "gm" if kind == "pit" else "all")
        if kind == "start":
            vis = "all"                   # стартовую зону игроки видят всегда: им в неё вставать
        props = jload(row["props"]) if row is not None else {"v": 1, "kind": kind}
        if kind == "pit" and f.get("depth") is not None:
            depth = f.get("depth", type=int)
            props["depth"] = depth if depth is not None and 0 < depth <= 5000 else 0
        if kind == "portal" and f.get("to") is not None:
            to = db.execute("SELECT id FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field' AND id != ?", (f.get("to", type=int), m["campaign_id"], mid)).fetchone()
            props["to"] = to["id"] if to else 0
        geom = json.dumps({"v": 1, "cells": sorted(cells)})
        before = {f"s{row['id']}": dict(row)} if row is not None else {}
        if row is None:
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, 'zone', 'cells', ?, ?, ?, ?, ?)",
                             (mid, geom, json.dumps(props, ensure_ascii=False), vis, now(), now())).lastrowid
            before = {f"s{sid}": None}
        else:
            sid = row["id"]
            db.execute("UPDATE vtt_shapes SET geom = ?, props = ?, vis = ?, updated_at = ? WHERE id = ?", (geom, json.dumps(props, ensure_ascii=False), vis, now(), sid))
        after = {f"s{sid}": dict(db.execute("SELECT * FROM vtt_shapes WHERE id = ?", (sid,)).fetchone())}
        diff = len(cells) - was
        name = "труднопроходимой" if kind == "difficult" else f"«{ZONES[kind].lower()}»"
        K.write_op(m, "edit", [], before, after, "Местность: " + (f"+{diff} кл." if diff > 0 else f"−{-diff} кл." if diff < 0 else "изменена") + " " + name)
        return K.done(m, c, f.get("since", type=int))
