"""Связанные карты одной земли: регион (кусок мира крупнее), другое время (до войны и после) и другой слой (Подземье, иной план).

Связь лежит в map_worlds: parent — карта, от которой пошли, rel — region, epoch или plane, rel_name — как называется это время или
слой, box — какой кусок занимает регион. Названия самой первой карты («Сейчас», «Поверхность») и порядок времён — в opts
(epoch, plane, ord). Игрок видит только опубликованные карты: закрытая эпоха не попадает даже в переключатель.
"""
import json
from types import SimpleNamespace

from flask import redirect, request, url_for

from . import world_data as WD

DEFAULT = {"epoch": "Сейчас", "plane": "Поверхность"}
KINDS = ("epoch", "plane")


def box_of(v):
    """«0.1,0.2,0.4,0.5» → кусок карты в долях; негодный — None."""
    try:
        x0, y0, x1, y1 = (float(q) for q in str(v or "").split(","))
    except ValueError:
        return None
    return [x0, y0, x1, y1] if 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1 and x1 - x0 >= .04 else None


def install(a):
    app, get_db = a.app, a.get_db

    def opts(raw):
        try:
            d = json.loads(raw or "{}")
        except ValueError:
            d = {}
        return d if isinstance(d, dict) else {}

    def family(cid):
        """Карты кампании, которые видит этот человек: {номер: карта}. Связь с невидимой картой остаётся только номером."""
        rows = get_db().execute("""SELECT m.*, w.parent, w.rel, w.rel_name, w.opts, w.box, w.map_id AS drawn FROM campaign_maps m LEFT JOIN map_worlds w ON w.map_id = m.id
                                   WHERE m.campaign_id = ? AND m.kind = 'world'""" + ("" if a.is_admin() else " AND m.published = 1") + " ORDER BY m.id", (cid,)).fetchall()
        return {r["id"]: SimpleNamespace(row=r, id=r["id"], title=a.eyes(r)["title"], veiled=a.is_admin() and a.veil_of("map", r["id"]) is not None, locked=not r["published"], drawn=r["drawn"] is not None, parent=r["parent"], rel=r["rel"] if r["parent"] else "",
                                         rel_name=r["rel_name"], opts=opts(r["opts"]), box=r["box"]) for r in rows}

    def head_of(x, rel):
        """С какой карты начинается ряд времён или слоёв, в котором стоит x."""
        return x.parent if x.rel == rel else x.id

    def name_of(x, rel):
        return x.rel_name if x.rel == rel else x.opts.get(rel) or DEFAULT[rel]

    def row_of(maps, head, rel):
        """Все карты ряда по порядку: времена — от раннего к позднему, слои — от поверхности."""
        out = [x for x in maps.values() if x.id == head or (x.rel == rel and x.parent == head)]
        return sorted(out, key=lambda x: (x.opts.get("ord", 0) if rel == "epoch" else 0, x.id != head, x.id))

    def top_of(maps, x):
        """Карта, под которой x стоит в списке карт кампании: регионы, времена и слои своих вкладок не занимают."""
        for _ in range(20):
            if not x.rel:
                break
            if x.parent in maps:
                x = maps[x.parent]
            else:
                x = row_of(maps, x.parent, x.rel)[0] if x.rel in KINDS else x
                break
        return x

    def links(m):
        """Для экрана «Карта»: вкладки, путь назад, ряд времён, ряд слоёв и регионы с рамками."""
        maps = family(m["campaign_id"])
        me = maps[m["id"]]
        top = top_of(maps, me)
        out = {"tops": [x for x in maps.values() if top_of(maps, x) is x], "top": top.id, "me": me, "up": None, "regions": []}
        if me.rel == "region" and me.parent in maps:
            up = maps[me.parent]
            out["up"] = {"id": up.id, "title": up.title}
        for rel in KINDS:
            row = row_of(maps, head_of(me, rel), rel)
            out[rel] = [{"id": x.id, "name": name_of(x, rel), "title": x.title, "on": x.id == me.id, "locked": x.locked, "ord": x.opts.get("ord", 0)} for x in row] if len(row) > 1 else []
        for x in maps.values():
            box = box_of(x.box) if x.rel == "region" and x.parent == me.id else None
            if box:
                out["regions"].append({"id": x.id, "title": x.title, "box": box, "locked": x.locked})
        for x in out["epoch"]:
            x["src"] = "" if x["on"] else a.map_payload(maps[x["id"]].row)["src"]            # для шторки «Сравнить»: игроку — его картинка, с туманом
        return out

    def rename(maps, me, rel, f):
        """Названия времён или слоёв из окна (n_<номер карты>)."""
        for x in row_of(maps, head_of(me, rel), rel):
            name = " ".join((f.get(f"n_{x.id}") or "").split())[:60]
            if not name or name == name_of(x, rel):
                continue
            if x.rel == rel:
                get_db().execute("UPDATE map_worlds SET rel_name = ? WHERE map_id = ?", (name, x.id))
            else:
                x.opts[rel] = name
                get_db().execute("UPDATE map_worlds SET opts = ? WHERE map_id = ?", (json.dumps(x.opts, ensure_ascii=False), x.id))

    @app.route("/map/<int:mid>/link", methods=["POST"])
    @a.admin_required
    def map_link(mid):
        """Другое время или слой этой земли. Копия создаётся сразу, пещеры и новый план рисует редактор."""
        m, f = a.get_map(mid), request.form
        maps, rel, here = family(m["campaign_id"]), f.get("rel"), url_for("campaign_map", cid=m["campaign_id"], m=mid)
        me = maps.get(mid)
        if rel not in KINDS or me is None or not me.drawn:
            return redirect(here)
        rename(maps, me, rel, f)
        name, how, head = " ".join((f.get("name") or "").split())[:60], f.get("how") or "same", head_of(me, rel)
        db, cid = get_db(), m["campaign_id"]
        if not name:
            a.bump(cid)
            db.commit()
            return redirect(here)
        if rel == "plane" and how in ("under", "new"):
            db.commit()
            return redirect(url_for("world_new", cid=cid, plane=head, over=mid, how=how, name=name))
        base = maps[head].title if head in maps else m["title"]
        new = a.map_copy(m, cid, f"{base[:80 - len(name) - 3]} · {name}", parent=head, rel=rel, rel_name=name)
        if rel == "epoch":
            order = [x.opts.get("ord", 0) for x in row_of(maps, head, rel)]
            o = opts(a.world_row(new)["opts"])
            o["ord"] = min(order) - 1 if f.get("when") != "after" else max(order) + 1
            db.execute("UPDATE map_worlds SET opts = ? WHERE map_id = ?", (json.dumps(o, ensure_ascii=False), new))
        elif f.get("style") in WD.STYLE:
            db.execute("UPDATE map_worlds SET style = ? WHERE map_id = ?", (f["style"], new))
        a.bump(cid)
        db.commit()
        return redirect(url_for("world_draw", mid=new))

    def start(c, q):
        """Новая карта из готовой для редактора: ?region=<карта>&box=… или ?plane=<карта>&how=under|new&name=…"""
        maps = family(c["id"])
        src = maps.get(q.get("region", type=int) or q.get("over", type=int) or 0)
        if src is None or not src.drawn:
            return {}
        url = url_for("world_data", mid=src.id)
        back = url_for("campaign_map", cid=c["id"], m=src.id)
        style = a.world_row(src.id)["style"]
        if q.get("region"):
            box = box_of(q.get("box"))
            return {"back": back, "style": style, "from": {"how": "region", "world": url, "box": box}, "link": {"parent": src.id, "rel": "region", "box": ",".join(f"{v:.5f}" for v in box)}} if box else {}
        head, name = q.get("plane", type=int), " ".join((q.get("name") or "").split())[:60] or "Другой слой"
        out = {"back": back, "name": name, "link": {"parent": head if head in maps else src.id, "rel": "plane", "rel_name": name}}
        if q.get("how") == "under":
            out.update(above=url, seasons=0, style="under", **{"from": {"how": "under", "world": url}})
        return out

    def above(mid):
        """Карта поверхности над этими пещерами: новые пещеры получат ходы под её подземельями."""
        w = a.world_row(mid)
        return url_for("world_data", mid=w["parent"]) if w["rel"] == "plane" and w["parent"] and a.world_row(w["parent"]) is not None else ""

    a.link_start, a.link_above = start, above

    drop = a.world_drop

    def heirs(m):
        """Первую карту ряда удалили: её место занимает следующая, остальные держатся за неё."""
        db = get_db()
        for rel in KINDS:
            kids = db.execute("SELECT * FROM map_worlds WHERE parent = ? AND rel = ? ORDER BY map_id", (m["id"], rel)).fetchall()
            if not kids:
                continue
            first, o = kids[0], opts(kids[0]["opts"])
            o[rel] = first["rel_name"]
            db.execute("UPDATE map_worlds SET parent = NULL, rel = '', rel_name = '', opts = ? WHERE map_id = ?", (json.dumps(o, ensure_ascii=False), first["map_id"]))
            db.execute("UPDATE map_worlds SET parent = ? WHERE parent = ? AND rel = ?", (first["map_id"], m["id"], rel))
        drop(m)

    a.world_drop = heirs
    app.jinja_env.globals["map_links"] = links
