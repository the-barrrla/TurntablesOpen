"""Новое звание героя во фракции: сцена с гербом на телевизоре и строка «что это даёт» на странице фракции.

Звание по-прежнему можно вписать молча, полем в списке членов. Кнопка с короной делает из этого событие. Сцену видят все, поэтому
она идёт, только если отряд знает и фракцию, и что герой в ней состоит. Тайному члену придёт плашка ему одному.
Подключение: install(a) после factions.install. Рисунок сцены — static/faction-tv.js.
"""
import json

from turntables import crests, stage

SECS = 13
GOLD = "#e0b35a"


def upgrade(db):
    if "rank_gives" not in {r[1] for r in db.execute("PRAGMA table_info(factions)")}:
        db.execute("ALTER TABLE factions ADD COLUMN rank_gives TEXT NOT NULL DEFAULT '{}'")          # {звание: что оно даёт}


def install(a):
    fac, get_db = a.fac, a.get_db
    a.affliction_tables += ("faction_members",)
    stage.NAMES["rank"], stage.HOLD["rank"] = "Новое звание", SECS

    def words(raw, n):
        return " ".join(str(raw or "").split())[:n]

    def gives(f):
        try:
            got = json.loads(f.row["rank_gives"] or "{}")
        except ValueError:
            got = {}
        return got if isinstance(got, dict) else {}

    def colors(f, real=False):
        """Два цвета герба, под которым фракцию знают (real — настоящего): ими освещён зал. У своей картинки — золото."""
        masked = f.masked and not real
        raw = f.row["mask_crest"] if masked else f.row["crest"]
        if raw.startswith("p"):
            return [GOLD, GOLD]
        spec = raw[2:] if raw.startswith("c:") and crests.clean(raw[2:]) else crests.auto(f.face if masked else f.name)
        return [crests.TINCTURES[k][1] for k in spec.split(".")[2:4]]

    fac.colors = colors

    def act_promote(f, form):
        db = get_db()
        m = db.execute("SELECT * FROM faction_members WHERE id = ? AND faction_id = ? AND kind = 'pc'", (form.get("member", type=int), f.id)).fetchone()
        who = fac.hero(f.cid, m["ref_id"]) if m else None
        if who is None:
            raise fac.Stop("Этого героя во фракции уже нет.")
        rank, give = words(form.get("rank"), 60), words(form.get("gives"), 200)
        if not rank:
            raise fac.Stop("Впишите звание.")
        if rank == m["rank"]:
            raise fac.Stop("Это звание у героя уже есть.")
        known = gives(f)
        if give:
            known[rank] = give
        else:
            known.pop(rank, None)
        open_ = f.known and m["shown"] and who["id"] not in {h["id"] for h in a.app.jinja_env.globals["hero_hidden"](f.cid)}
        show = open_ and form.get("tv") == "1"
        snap = a.Snapshot().row("faction_members", m["id"])
        db.execute("UPDATE faction_members SET rank = ? WHERE id = ?", (rank, m["id"]))
        db.execute("UPDATE factions SET rank_gives = ? WHERE id = ?", (json.dumps(known, ensure_ascii=False), f.id))
        fac.add_event(f, "rank", f"{who['name']}, {f.face if open_ or not m['shown'] else f.name}: новое звание «{rank}»", who=None if open_ else who, why=f"{who['name']}: {rank}" if open_ else f"Новое звание: {rank}",
                      told=True, snap=snap, data={"who": who["name"], "rank": rank, "stage": show})
        if show:
            a.stage_put(f.cid, "rank", {"who": who["name"], "rank": rank, "name": f.face, "crest": f.crest("f"), "colors": colors(f)})
            a.stage_wake(f.cid)
        return f"{who['name']}: {rank}"

    def page(f, members):
        known = gives(f)
        up = {}
        for m in members:
            if m["kind"] != "pc":
                continue
            i = f.ranks.index(m["rank"]) + 1 if m["rank"] in f.ranks else 0
            nxt = f.ranks[i] if i < len(f.ranks) else ""
            up[m["id"]] = {"member": m["id"], "rank": nxt, "gives": known.get(nxt, ""), "tv": bool(m["shown"] and f.known)}
        return {"promote": up, "rank_gives": known}

    def pubs(f, out, mine, full):
        """Что даёт звание, узнаёт только игрок этого героя."""
        if full:
            known = gives(f)
            out["ranks"] = [{"name": m["name"], "rank": m["rank"], "gives": known.get(m["rank"], "")} for m in out["members"] if m["kind"] == "pc" and m["ref"] in mine and m["rank"]]

    def plaque(e, f, x, tv):
        d = json.loads(e["data"] or "{}")
        if not d or tv and d.get("stage"):
            return False
        x.update(say=f"{d['who']}. Новое звание: {d['rank']}")
        return True

    fac.acts["promote"] = act_promote
    fac.page.append(page)
    fac.pubs.append(pubs)
    fac.looks["rank"] = ("u-crown", "")
    fac.news["rank"] = lambda e: ""
    fac.plaques["rank"] = plaque
