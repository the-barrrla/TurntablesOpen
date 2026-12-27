"""Страна на нарисованной карте мира и фракция — одно целое.

У страны в файле мира (head.lands) лежит метка фракции f — «номер-отпечаток». Отпечаток считается из кампании и дня создания фракции,
поэтому в чужой кампании или на другом сайте та же карта ни к какой фракции не прицепится. Отсюда у страны герб, союзники и враги.

На экране «Карта» и на телевизоре поверх карты ложатся каёмка страны её цветом, герб посреди неё и спорная граница: полосы там, где
встречаются враждующие страны (красные) и соперники (рыжие). Всё это — в той же картинке, что земли фракций (faction_lands.py), и с теми
же правилами: игрокам только знакомые фракции, только открытые связи и только там, где нет тумана. Страна под ложным лицом игрокам не
показывается вовсе: её название выдало бы, кто это.

В редакторе гербы и отношения раздаёт static/worldmap/allies.js. Подключение: install(a) после faction_lands.install.
"""
import hashlib
import json
import math

import numpy as np
from flask import request, url_for
from PIL import Image, ImageFilter

from . import crests
from . import world_data as WD
from .factions_data import LINKS

CELL = 4                                                            # клетка мира на листе 1600×1000
FRONT = {"war": ((176, 30, 22), .17, .9), "rival": ((214, 128, 34), .3, .72)}      # цвет полос, как далеко от границы (меньше — шире), плотность


def tag(f):
    return f"{f.id}-{hashlib.md5(f'{f.id}|{f.cid}|{f.row['created_at']}'.encode()).hexdigest()[:6]}"


def by_tag(facs, raw):
    """Фракция по метке из файла мира; метка чужой кампании или удалённой фракции — None."""
    n = str(raw or "").split("-")[0]
    f = facs.get(int(n)) if n.isdigit() else None
    return f if f is not None and tag(f) == raw else None


def own_of(w):
    """Чья земля: массив 250×400 с номерами стран, вода и ничьё — 0."""
    if getattr(w, "_own", None) is None:
        h = np.frombuffer(w.layers[:WD.N * 2], "<i2").reshape(WD.GH, WD.GW) / WD.HK - w.sea
        own = np.frombuffer(w.layers[WD.N * 5:WD.N * 6], "u1").reshape(WD.GH, WD.GW).copy()
        own[h < 0] = 0
        w._own = own
    return w._own


def hearts(own, spots, names):
    """Где встанут гербы: {страна: клетка (x, y)}. Герб закрывает меньше всего подписей и чужих гербов, не вылезает за границу и держится
    середины страны; первыми выбирают большие страны. То же самое в редакторе считает static/worldmap/allies.js (measure)."""
    ink, out = np.zeros((WD.GH, WD.GW), "i4"), {}

    def put(x0, y0, x1, y1, n):
        ink[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] += n

    for x, y, half in names:
        put(x - half, y - 5, x + half + 1, y + 6, 4)
    for x, y, half in spots:
        put(x - 6, y - 7, x + 7, y + 3, 2)
        put(x - half, y + 3, x + half + 1, y + 11, 2)
    ids, area = np.unique(own[own > 0], return_counts=True)
    for i in ids[np.lexsort((ids, -area))]:
        deep, im = np.zeros(own.shape, "i4"), Image.fromarray(np.pad(own == i, 1).astype("u1") * 255)
        for _ in range(12):
            a = np.asarray(im)[1:-1, 1:-1] > 0
            if not a.any():
                break
            deep += a
            im = im.filter(ImageFilter.MinFilter(3))
        ys, xs = np.nonzero(own == i)
        my, mx, fit = ys.mean(), xs.mean(), deep[ys, xs] >= min(7, deep.max())
        ys, xs = ys[fit], xs[fit]
        x0, x1, y0, y1 = (v.clip(0, n) for v, n in ((xs - 12, WD.GW), (xs + 13, WD.GW), (ys - 13, WD.GH), (ys + 15, WD.GH)))
        s = np.pad(ink, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        k = np.argmin(s[y1, x1] - s[y0, x1] - s[y1, x0] + s[y0, x0] + (12 - deep[ys, xs]) * 25 + np.hypot(ys - my, xs - mx))
        out[int(i)] = x, y = int(xs[k]), int(ys[k])
        put(x - 12, y - 13, x + 13, y + 15, 4)
    return out


def paint(size, own, rows, ties):
    """Прозрачная картинка: каёмка каждой страны и полосы на спорных границах. rows — (номер, цвет), ties — (номер, номер, связь)."""
    w, h = size
    out, big, kx, ky = np.zeros((h, w, 4), "f4"), {}, w / WD.GW, h / WD.GH

    def box_of(i):
        """Где страна на картинке, с запасом на размытие: считать всю карту ради маленькой страны незачем."""
        ys, xs = np.nonzero(own == i)
        return (max(0, int((xs.min() - 9) * kx)), max(0, int((ys.min() - 9) * ky)), min(w, int((xs.max() + 10) * kx)), min(h, int((ys.max() + 10) * ky)))

    def mix(box, rgb, alpha):
        part = out[box[1]:box[3], box[0]:box[2]]
        a0 = part[..., 3]
        a1 = alpha + a0 * (1 - alpha)
        k = np.where(a1 > 0, alpha / np.maximum(a1, 1e-6), 0)[..., None]
        part[..., :3] = part[..., :3] * (1 - k) + np.array(rgb, "f4") * k
        part[..., 3] = a1

    def soft(i, r, box):
        return np.asarray(big[i].crop(box).filter(ImageFilter.GaussianBlur(r)), "f4") / 255

    for i, _ in rows:
        big[i] = Image.fromarray((own == i).astype("u1") * 255).resize(size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(w * .0022))
    for i, color in rows:
        box = box_of(i)
        m = np.clip((np.asarray(big[i].crop(box), "f4") / 255 - .5) * 6 + .5, 0, 1)
        mix(box, tuple(int(color[k:k + 2], 16) for k in (1, 3, 5)), m * (.07 + .62 * np.clip((1 - soft(i, w * .0075, box)) * 2, 0, 1)))
    step = max(8, w / 90)
    for a, b, kind in ties:
        p, q, (rgb, far, thick) = box_of(a), box_of(b), FRONT[kind]
        box = (max(p[0], q[0]), max(p[1], q[1]), min(p[2], q[2]), min(p[3], q[3]))
        if box[0] >= box[2] or box[1] >= box[3]:                      # страны друг от друга далеко
            continue
        y, x = np.mgrid[box[1]:box[3], box[0]:box[2]]
        wave = np.clip((np.abs(((x + y) / step) % 1 - .5) - .25) * step * .7 + .5, 0, 1)          # косые полосы с мягким краем
        z = np.clip((np.minimum(soft(a, w * .0085, box), soft(b, w * .0085, box)) - far) / .06, 0, 1)
        mix(box, (250, 240, 214), z * .55)
        mix(box, rgb, z * wave * thick)
    return Image.fromarray(np.dstack([out[..., :3], out[..., 3:] * 255]).clip(0, 255).astype("uint8"), "RGBA")


def install(a):
    app, fac, get_db = a.app, a.fac, a.get_db

    def links(cid):
        """Связи фракций: {(меньший номер, больший): строка}."""
        return {(r["a"], r["b"]): r for r in get_db().execute("SELECT * FROM faction_links WHERE campaign_id = ?", (cid,))}

    def realms_of(m, facs):
        """Страны карты, у которых есть фракция, — глазами смотрящего; нет таких — None. Зовёт faction_lands.py."""
        w = a.world_of(m["id"])
        if w is None:
            return None
        own, admin, rows = own_of(w), a.is_admin(), []
        for l in w.head.get("lands") or []:
            f = by_tag(facs, l.get("f"))
            if f is not None and (admin or not f.masked) and (own == int(l["id"])).any():
                rows.append((int(l["id"]), l["c"], str(l.get("t") or ""), f))
        if not rows:
            return None
        ties = {k: r["kind"] for k, r in links(m["campaign_id"]).items() if admin or r["shown"]}

        def tie(x, y):
            return ties.get((min(x, y), max(x, y)))

        spots = [(int(p["x"] * WD.GW), int(p["y"] * WD.GH), int(len(p["title"]) * 1.4)) for p in get_db().execute("SELECT x, y, title FROM map_places WHERE map_id = ? AND x IS NOT NULL", (m["id"],))]
        pic = next((p for p in json.loads(a.world_row(m["id"])["pics"] or "{}").values() if p.get("file") == m["file"]), {})
        names = [(x // CELL, y // CELL, n // CELL // 2) for x, y, n in pic.get("lands") or []]
        for q in w.head.get("names") or []:                           # подписи гор, лесов и морей: наклонные, поэтому точками вдоль строки
            ang, half = float(q.get("ang") or 0), float(q.get("len") or 0)
            names += [(int((q["x"] + math.cos(ang) * half * t / 8) // CELL), int((q["y"] + math.sin(ang) * half * t / 8) // CELL), 2) for t in range(-4, 5)]
        seen = w.__dict__.setdefault("_hearts", {})
        if seen.get("spots") != (spots, names):
            seen.clear()
            seen["spots"] = spots, names
            seen.update(hearts(own, spots, names))
        pins = []
        for i, _, title, f in rows:
            x, y = seen[i]
            near, done = [], {f.id}
            for _, _, _, o in rows:
                if o.id not in done and tie(f.id, o.id):
                    done.add(o.id)
                    near.append({"kind": tie(f.id, o.id), "word": LINKS[tie(f.id, o.id)], "name": o.name if admin else o.face, "crest": o.crest(real=admin)})
            pins.append({"id": f"r{i}", "x": round((x + .5) / WD.GW, 4), "y": round((y + .5) / WD.GH, 4), "title": title, "f": f, "ties": sorted(near, key=lambda q: list(LINKS).index(q["kind"]))})
        front = [(i, j, tie(f.id, o.id)) for n, (i, _, _, f) in enumerate(rows) for j, _, _, o in rows[n + 1:] if tie(f.id, o.id) in FRONT]
        flat = [(i, c) for i, c, _, _ in rows]
        return {"key": [a.world_row(m["id"])["rev"], flat, front], "pins": pins, "paint": lambda size: paint(size, own, flat, front)}

    a.realms_of = realms_of

    # ---------- редактор карт ----------
    def book(cid):
        return {"list": [{"tag": tag(f), "id": f.id, "name": f.name, "crest": f.crest(real=True), "url": url_for("faction", fid=f.id)} for f in fac.book(cid).values()],
                "ties": [[r["a"], r["b"], r["kind"]] for r in links(cid).values()], "words": LINKS}

    a.realm_cfg = lambda cid: dict(book(cid), post=url_for("world_realm", cid=cid))

    @app.route("/campaign/<int:cid>/world/realm", methods=["POST"])
    @a.admin_required
    def world_realm(cid):
        """Редактор карт: add — завести фракции странам (уже есть с таким названием — взять её), tie — отношения двух фракций."""
        a.get_campaign(cid)
        db, act, got = get_db(), request.form.get("action"), []
        try:
            items = json.loads(request.form.get("items") or "[]")[:60 if act == "add" else 400]
            if act == "add":
                for q in items:
                    name = " ".join(str(q["t"] or "").split())[:100]
                    f = next((f for f in fac.book(cid).values() if f.name.casefold() == name.casefold()), None)
                    if f is None:
                        fid = fac.new_faction(cid, name)
                        db.execute("UPDATE factions SET crest = ? WHERE id = ?", ("c:" + crests.dyed(name, q.get("c")), fid))
                        fac.forget()
                        f = fac.book(cid)[fid]
                    got.append(tag(f))
            elif act == "tie":
                have = links(cid)
                for x, y, kind in items:
                    x, y = sorted((int(x), int(y)))
                    if x == y or x not in fac.book(cid) or y not in fac.book(cid):
                        continue
                    if kind not in LINKS:
                        db.execute("DELETE FROM faction_links WHERE a = ? AND b = ?", (x, y))
                    elif (x, y) in have:                       # пояснение и «видно игрокам» остаются как были
                        db.execute("UPDATE faction_links SET kind = ? WHERE a = ? AND b = ?", (kind, x, y))
                    else:
                        db.execute("INSERT INTO faction_links (campaign_id, a, b, kind) VALUES (?, ?, ?, ?)", (cid, x, y, kind))
            else:
                return {"ok": False, "error": "Неизвестное действие."}, 400
        except fac.Stop as e:
            db.rollback()
            fac.forget()
            return {"ok": False, "error": str(e)}, 400
        except (KeyError, TypeError, ValueError):
            db.rollback()
            return {"ok": False, "error": "Не получилось прочитать запрос."}, 400
        a.bump(cid)
        db.commit()
        return {"ok": True, "got": got, **book(cid)}
