"""Вход в место прямо с карты мира: город, замок, подземелье, стоянка. Рисует браузер (static/mapdive.js), здесь — что именно
построить: вид места, местность под ним, берег и холод. Число берётся из номера места, поэтому несохранённое место каждый раз
одно и то же. В кампанию оно попадает обычным путём: город — town_create, остальное — plan_create, оба с полем place.
"""
import math
import random
import re
import zlib

from flask import abort, url_for

from . import world_data as WD

SEA_NEAR = 30          # до воды не дальше: место стоит у берега (в единицах карты, 1600 на всю ширину)
RIVER_NEAR = 14
PLAN_FILES = ("plan", "gen", "things", "draw", "land", "wild", "house", "ship", "castle")          # static/plan без редактора
LAKE = 700             # водоём меньше стольких клеток — озеро
GROUND = {"forest": "forest", "jungle": "forest", "hills": "mountain", "mountains": "mountain", "high": "mountain", "swamp": "swamp",
          "desert": "desert", "arctic": "snow", "waste": "desert"}
GREEN = {"road", "forest", "field", "cross", "bridge", "ford", "camp", "ruins"}          # где бывает зима (static/plan/wild.js)
STYLE_OF = {"parchment": "parchment", "old": "parchment", "sketch": "ink", "dark": "night", "under": "night"}          # стиль карты мира → стиль города

# слово в названии → (что строить, настройки, у каких видов мест)
WORDS = [(re.compile(rx, re.I), build, o, set(kinds.split())) for rx, build, o, kinds in (
    (r"корабл|галеон|шхун|каравелл|фрегат", "ship", {"place": "reef", "state": "worn"}, "ruins danger treasure poi camp"),
    (r"склеп|гробниц|усыпальн|курган|некропол|кладбищ|могил|катакомб", "dungeon", {"theme": "crypt"}, "dungeon ruins temple danger treasure poi"),
    (r"шахт|штольн|рудник|копи\b|прииск", "dungeon", {"theme": "mine"}, "dungeon ruins danger treasure poi camp"),
    (r"тюрьм|темниц|каземат|острог", "dungeon", {"theme": "prison"}, "dungeon ruins danger poi"),
    (r"пещер|грот|логов|берлог|расселин|разлом|провал", "cave", {}, "dungeon ruins danger treasure poi"),
    (r"храм|часовн|святилищ|алтар|монастыр|собор", "dungeon", {"theme": "temple"}, "dungeon ruins"),
    (r"мельниц", "house", {"k": "mill"}, "ruins danger poi"),
    (r"таверн|трактир|корчм", "house", {"k": "tavern"}, "poi camp danger"),
    (r"постоял\w* двор", "house", {"k": "inn"}, "poi camp danger"),
    (r"\bмост", "road", {"theme": "bridge"}, "danger poi"),
    (r"\bброд\b", "road", {"theme": "ford"}, "danger poi"),
    (r"перекр[её]ст|развилк|распуть", "road", {"theme": "cross"}, "danger poi"),
    (r"ущель|каньон", "road", {"theme": "gorge"}, "danger poi camp"),
    (r"битв|сражени|побоищ", "road", {}, "ruins danger poi"),
)]
LEFT = re.compile(r"заброш|разруш|руин|развалин|недостро|м[её]ртв|покинут|сожж|сгорев", re.I)
SIEGE = re.compile(r"осад|осажд", re.I)
QUIET = {"house": ("loot",), "road": ("foes", "loot", "traps"), "castle": ("foes", "loot"), "ship": ("foes", "loot")}          # что расставить внутри; остальным — всё


def seed_of(mid, pid):
    """Число места: одно и то же при каждом входе."""
    return 1 + zlib.crc32(f"{mid}:{pid}".encode()) % 999983


def shore(w, x, y):
    """Вода рядом с точкой: ("coast" | "lake" | "river" | "", в какой стороне море — радианы или None)."""
    wet = []
    for r in (8, 16, 23, SEA_NEAR):
        for q in range(16):
            a = q * math.pi / 8
            u, v = x + r * math.cos(a) / WD.MW, y + r * math.sin(a) / WD.MH
            if 0 <= u < 1 and 0 <= v < 1 and w.h(u, v) < 0:
                wet.append((a, w.cell(u, v), r))
        if len(wet) > 3:
            break
    if wet:
        seen, todo = {wet[0][1]}, [wet[0][1]]
        while todo and len(seen) <= LAKE:                    # маленький водоём — озеро, большой — море
            k = todo.pop()
            i, j = k % WD.GW, k // WD.GW
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (j + dj) * WD.GW + i + di
                if 0 <= i + di < WD.GW and 0 <= j + dj < WD.GH and n not in seen and w.h((i + di + .5) / WD.GW, (j + dj + .5) / WD.GH) < 0:
                    seen.add(n)
                    todo.append(n)
        side = math.atan2(sum(math.sin(a) for a, _, _ in wet), sum(math.cos(a) for a, _, _ in wet))
        return ("coast" if len(seen) > LAKE else "lake"), round(side / (math.pi / 4)) * math.pi / 4
    px, py = x * WD.MW, y * WD.MH
    for r in w.head.get("rivers") or []:
        line = (r.get("p") if isinstance(r, dict) else None) or []
        for (ax, ay), (bx, by) in zip((q[:2] for q in line), (q[:2] for q in line[1:])):
            n = (bx - ax) ** 2 + (by - ay) ** 2
            t = min(1, max(0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / n)) if n else 0
            if math.hypot(ax + (bx - ax) * t - px, ay + (by - ay) * t - py) < RIVER_NEAR:
                return "river", None
    return "", None


def land_at(w, x, y):
    """Что вокруг места. Карта загружена картинкой — местность неизвестна, считаем её полями."""
    if w is None:
        return {"ground": "fields", "cold": False, "water": "", "side": None, "deep": False}
    ground = w.terrain_at(x, y)
    water, side = ("", None) if w.deep else shore(w, x, y)
    return {"ground": ground, "cold": ground == "arctic" or w.climate_at(x, y) == "cold", "water": water, "side": side, "deep": w.deep}


def inside(kind, title, cap, land, seed, look="color"):
    """Что строить внутри места → {as, kind, o, style, want}. Одинаковые данные дают одинаковый ответ."""
    r = random.Random(seed)
    season = "winter" if land["cold"] else "summer"

    def plan(build, **o):
        if build in ("house", "castle") or build == "road" and o.get("theme") in GREEN:
            o["season"] = season
        return {"as": "plan", "kind": build, "o": o, "want": [] if kind in ("camp", "poi") else list(QUIET.get(build, ("foes", "loot", "traps")))}

    if kind in ("city", "port", "village"):
        size = "big" if cap else r.choice(("village", "village", "large", "hamlet")) if kind == "village" else r.choice(("town", "city") if kind == "port" else ("town", "city", "city"))
        o = {"size": size, "water": "coast" if kind == "port" and land["water"] != "lake" else land["water"] or "none",
             "wall": int(kind != "village" and (cap or r.random() < .55)), "castle": int(kind != "village" and (cap or r.random() < .25))}
        if land["side"] is not None and o["water"] == "coast":
            o["sea"] = round(land["side"], 4)
        return {"as": "town", "kind": "town", "o": o, "want": [], "style": "winter" if land["cold"] else STYLE_OF.get(look, "color")}
    if kind == "castle":
        state = "siege" if SIEGE.search(title) else "ruin" if LEFT.search(title) else "lived"
        return plan("castle", size=r.choice(("small", "medium", "medium", "large")), form=r.choice(("square", "wedge", "ring")), moat="none" if land["ground"] in ("mountains", "high", "desert") else r.choice(("water", "dry", "none")), state=state)
    if land["ground"] == "sea" and kind in ("danger", "treasure", "poi", "ruins"):
        return plan("ship", k=r.choice(("sloop", "trader", "trader", "warship")), place="sea", sea="ice" if land["cold"] else r.choice(("calm", "wave", "storm")), state="ghost" if kind == "ruins" else "worn" if kind == "treasure" else "sound")
    for rx, build, o, kinds in WORDS:
        if kind in kinds and rx.search(title):
            if build in ("dungeon", "cave"):
                o = {**o, "size": r.choice(("small", "medium", "medium", "large")), "floors": r.choice((1, 1, 2)), "water": int(land["water"] != "" or r.random() < .3)}
            elif build == "ship":
                o = {**o, "k": r.choice(("sloop", "trader", "warship")), "sea": "ice" if land["cold"] else "calm"}
            elif build == "road":
                o = {"theme": GROUND.get(land["ground"], "field"), **o, "event": "battle" if kind != "poi" or not o else "none"}
            return plan(build, **o)
    if kind == "temple":
        return plan("house", k="temple", size=r.choice(("medium", "medium", "large")), form=r.choice(("rect", "L", "T")))
    if kind == "tower":
        return plan("house", k="mage", size=r.choice(("small", "medium")))
    if kind in ("dungeon", "ruins"):
        theme = r.choice(("crypt", "temple", "prison") if kind == "ruins" else ("mix", "crypt", "prison", "temple", "lair"))
        return plan("dungeon", theme=theme, size=r.choice(("small", "medium", "medium", "large")), floors=r.choice((1, 1, 2)), rubble=int(kind == "ruins" or r.random() < .5), water=int(land["water"] != "" or r.random() < .3))
    if kind == "treasure" or land["deep"]:
        return plan("cave", size="small" if kind == "treasure" else "medium", floors=1, guard="vault" if kind == "treasure" else "none", water=int(land["water"] != ""), rubble=1)
    if kind == "camp":
        return plan("road", theme="camp", event="none")
    theme = GROUND.get(land["ground"]) or ("coast" if land["water"] == "coast" else "field")
    return plan("road", theme=theme, event="battle" if kind == "danger" else "none")


def install(a):
    app, get_db = a.app, a.get_db

    def leads(kind, ids, cid):
        """Место карты мира, которое ведёт на эту карту или поле. Игроку — только если и место, и карта ему открыты."""
        r = get_db().execute(f"""SELECT p.id, p.hidden, p.map_id, w.published FROM map_places p JOIN campaign_maps w ON w.id = p.map_id
                                 WHERE w.campaign_id = ? AND w.kind = 'world' AND p.goto IN ({', '.join('?' * len(ids))}) ORDER BY p.id DESC""", (cid, *[f"{kind}:{n}" for n in ids])).fetchall() if ids else []
        r = [x for x in r if a.is_admin() or (x["published"] and not x["hidden"])]
        return r[0] if r else None

    def up_from(kind, ids, cid):
        """Куда выйти из места: {title, url}; место в адресе — карта мира откроется над ним. Скрытое название игроку не говорим."""
        r = leads(kind, ids, cid)
        return {"title": a.eyes(a.get_map(r["map_id"]))["title"], "url": url_for("campaign_map", cid=cid, m=r["map_id"], _anchor=f"at={r['id']}")} if r else None

    a.up_from = up_from
    asset = app.jinja_env.globals["asset"]
    app.jinja_env.globals["dive_files"] = lambda: [asset(f"plan/{n}.js") for n in PLAN_FILES]

    def keep(cid, pid, goto):
        """Построенное место записано: точка на карте теперь ведёт в него."""
        get_db().execute("UPDATE map_places SET goto = ? WHERE id = ? AND map_id IN (SELECT id FROM campaign_maps WHERE campaign_id = ?)", (goto, pid or 0, cid))

    a.dive_keep = keep

    @app.route("/map/<int:mid>/dive/<int:pid>")
    @a.admin_required
    def map_dive(mid, pid):
        """Что построить внутри места — для браузера Мастера. Ничего не записывает."""
        m = a.get_map(mid)
        p = get_db().execute("SELECT * FROM map_places WHERE id = ? AND map_id = ? AND spot IS NULL", (pid, mid)).fetchone()
        if p is None or m["kind"] != "world" or a.town_row(mid) is not None:
            abort(404)
        w, seed = a.world_of(mid), seed_of(mid, pid)
        row = a.world_row(mid)
        got = inside(p["kind"] if p["kind"] in a.MAP_KINDS else "poi", p["title"], p["cap"], land_at(w, p["x"], p["y"]), seed, row["style"] if row is not None else "color")
        cid = m["campaign_id"]
        got.update(ok=True, id=pid, title=p["title"], seed=seed, create=url_for("town_create" if got["as"] == "town" else "plan_create", cid=cid))
        if got["as"] == "town":
            got["folk"] = url_for("town_folk", cid=cid)
        return got
