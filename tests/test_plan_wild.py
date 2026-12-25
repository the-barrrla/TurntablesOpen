"""Стычка в дороге (static/plan/wild.js, land.js): каждая местность строится, героям есть откуда выйти и до врагов есть путь; поле без тумана,
свет — по времени суток, скалы закрывают обзор, на мосту воды нет; встреча в пути сразу открывается на построенном поле."""
from vtt_util import *
import seed
from plan_util import make, send
from turntables import journey_rules as R, plan_stock as PS

gm, cid = client("gm", admin=True, create=False), seed.cid
NEW = f"/campaign/{cid}/plan"
ALL = dict(foes="1", loot="1", traps="1", heroes="4", level="3")


def qq(sql, *a):
    return q(sql, a)


# ---------- все местности, размеры, события и времена года ----------
plan, F = make("""(() => {
  const bad = [], seen = {}, W = Object.keys(PLAN.PLACES), ev = ['none', 'wagon', 'block', 'caravan', 'fire', 'battle'];
  W.forEach((theme, n) => { for (let s = 1; s <= 4; s++) { const o = {theme, seed: s * 71 + n, size: ['small', 'medium', 'large', 'medium'][s - 1], event: ev[(s + n) % 6], ambush: ['side', 'front', 'round'][(s + n) % 3], season: ['summer', 'autumn', 'winter'][s % 3], time: ['day', 'dusk', 'night'][s % 3]}, d = PLAN.road(o), f = d.floors[0], q = PLAN.field(f, d);
    const foes = q.spots.filter(z => z.k === 'foe'), wet = new Set(['water', 'deep', 'pit'].flatMap(k => (q.zones[k] || []).map(String))), rock = new Set(PLAN.pairs(f.solid).map(String));
    if (!foes.length || foes.some(z => z.c.length < 4)) bad.push(theme + s + ': врагам негде встать');
    if (q.start.length < 8 || q.start.some(c => wet.has(String(c)) || rock.has(String(c)))) bad.push(theme + s + ': героям негде выйти');
    if (foes.some(z => z.c.some(c => wet.has(String(c)) || rock.has(String(c))))) bad.push(theme + s + ': враг в воде или в скале');
    if (q.walls.some(w => w.slice(0, 4).some((v, i) => v < -0.01 || v > (i % 2 ? f.H : f.W) + 0.01))) bad.push(theme + s + ': стена за краем');
    if (JSON.stringify(PLAN.road(o)) !== JSON.stringify(d)) bad.push(theme + s + ': то же число дало другое поле');
    (seen[theme] = seen[theme] || {}); for (const k in q.zones) seen[theme][k] = 1; if (f.solid.length) seen[theme].cliff = 1; if (f.things.some(t => t.k === 'bridge')) seen[theme].bridge = 1; } });
  const d = PLAN.road({theme: 'bridge', seed: 5, time: 'night', event: 'wagon'}); d.bad = bad; d.seen = seen; return d; })()""")
bad, seen = plan.pop("bad"), plan.pop("seen")
ok(not bad, f"56 полей: у всех есть место для героев и врагов ({len(seen)} местностей): {bad[:3]}")
ok(set(seen) == set(PS.ROADS), "у каждой местности свой набор врагов")
want = {"bridge": {"deep", "bridge"}, "ford": {"water", "deep"}, "swamp": {"deep"}, "gorge": {"cliff"}, "mountain": {"cliff", "pit"}, "coast": {"deep", "cliff"}, "desert": {"cliff"}, "snow": {"ice", "rough"}, "field": {"rough"}}
ok(all(v <= set(seen[k]) for k, v in want.items()), "у моста глубина и мост, на перевале скала и обрыв, в снегах лёд")

# ---------- поле ----------
r = send(gm, NEW, plan, F, title="Горбатый мост", **ALL)
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and j["total"]["foes"] > 0, f"поле построено, враги на местах: {j.get('total')}")
m = qq("SELECT m.* FROM campaign_maps m JOIN map_plan_floors f ON f.map_id = m.id WHERE f.plan_id = ?", j["pid"])[0]
st = json.loads(m["settings"])
ok(m["title"] == "Горбатый мост" and m["folder"] == "" and st.get("fog", "none") == "none" and st["light"] == "dark", "под открытым небом тумана нет, ночью темно")
br = next(t for t in plan["floors"][0]["things"] if t["k"] == "bridge")
Z = {json.loads(s["props"])["kind"]: {tuple(c) for c in json.loads(s["geom"])["cells"]} for s in qq("SELECT * FROM vtt_shapes WHERE map_id = ? AND props LIKE '%kind%'", m["id"]) if "cells" in json.loads(s["geom"])}
mid = (int(br["x"]), int(br["y"]))
ok(len(Z["deep"]) > 40 and mid not in Z["deep"] | Z["water"], "река глубокая, под мостом клетки сухие")
T = qq("SELECT * FROM vtt_tokens WHERE map_id = ?", m["id"])
ok(T and all((int(t["x"] // 20), int(t["y"] // 20)) not in Z["deep"] for t in T), "никто из врагов не стоит в реке")
ok(P(gm, f"/map/{m['id']}/roam").status_code == 409, "бродячих чудовищ на дороге нет")

# время суток сменили в плане — на поле посветлело; своё освещение Мастера правка плана не трогает
plan["floors"][0]["light"], F[0]["light"] = "bright", "bright"
send(gm, f"/plan/{j['pid']}", plan, F, pics=[], rev="1", title="Горбатый мост")
ok(json.loads(qq("SELECT settings FROM campaign_maps WHERE id = ?", m["id"])[0]["settings"])["light"] == "bright", "сменили ночь на день в плане — на поле день")
with A.app.app_context():
    db = A.get_db()
    db.execute("UPDATE campaign_maps SET settings = json_set(settings, '$.light', 'dim') WHERE id = ?", (m["id"],))
    db.commit()
send(gm, f"/plan/{j['pid']}", plan, F, pics=[], rev="2", title="Горбатый мост")
ok(json.loads(qq("SELECT settings FROM campaign_maps WHERE id = ?", m["id"])[0]["settings"])["light"] == "dim", "освещение, которое Мастер выбрал на поле, осталось")

# ---------- встреча в пути ----------
ok(set(R.WILD) == set(R.TERRAIN) and set(R.WILD.values()) <= set(PS.ROADS) | {"cave"}, "для каждой местности дороги есть своё поле")
with A.app.app_context():
    db = A.get_db()
    wm = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, kind, created_at) VALUES (?, 'Мир', 'w.webp', 1000, 600, 'map', '2026-12-25')", (cid,)).lastrowid
    d = {"legs": [{"x": 900, "y": 300, "label": "Башня", "t": "swamp"}], "leg": 0, "day": 2, "go": "walk:normal", "season": "spring", "climate": "temperate", "seed": 3, "sky": {"2": "clear"}, "today": {"meet": 19}, "at": [100, 300], "from": [100, 300], "seen": [100, 300]}
    jid = db.execute("INSERT INTO journeys (campaign_id, map_id, status, data) VALUES (?, ?, 'road', ?)", (cid, wm, json.dumps(d))).lastrowid
    db.commit()
page = gm.get(f"{NEW}/new?kind=road&theme=swamp&season=summer&way={jid}").get_data(as_text=True)
ok('"theme": "swamp"' in page and f'"way": {jid}' in page, "окно начала открывается сразу на болоте")
sw, SF = make("PLAN.road({theme: 'swamp', seed: 4, size: 'small'})")
r = send(gm, NEW, sw, SF, title="Гать", way=str(jid), **ALL)
m2 = qq("SELECT m.* FROM campaign_maps m JOIN map_plan_floors f ON f.map_id = m.id WHERE f.plan_id = ?", r.get_json()["pid"])[0]
heroes = qq("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor LIKE 'pc:%'", m2["id"])
sx, sy = SF[0]["start"][0]
ok(heroes and all(abs(t["x"] / 20 - sx) < 6 and abs(t["y"] / 20 - sy) < 6 for t in heroes), f"отряд уже стоит на дороге: {len(heroes)}")
ok(json.loads(qq("SELECT data FROM journeys WHERE id = ?", jid)[0]["data"])["today"]["field"] == m2["id"], "в плашке дороги — ссылка на это поле")
print("ALL OK")
