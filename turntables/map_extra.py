"""Карта мира за пределами экрана: копия в другую кампанию, обрывок в руки игрокам, печать на A4 и A3, живая карта на телевизоре.

Обрывок рисует браузер Мастера (static/mapscrap.js): рваный или обгоревший край, для нарисованной карты — в любом стиле. Сюда
приходит готовая картинка и становится обычным материалом (handouts): с метками игроков, пересмотром и выбором, кому показать.
"""
import io
import json
import os
import shutil
import uuid

from flask import abort, make_response, redirect, render_template, request, url_for

from . import world_data as WD


def install(a):
    app, get_db = a.app, a.get_db

    def world_only(mid):
        m = a.get_map(mid)
        if m["kind"] != "world":
            abort(404)
        return m

    def twin(name):
        """Вторая копия файла картинки → её имя."""
        new = f"{uuid.uuid4().hex}.{name.rsplit('.', 1)[-1]}"
        shutil.copyfile(os.path.join(a.MAP_DIR, name), os.path.join(a.MAP_DIR, new))
        return new

    def copy_map(m, cid, title, **rel):
        """Копия карты с местами; путь отряда, туман и метки остаются у прежней. rel — parent, rel, rel_name: связь с картой-образцом."""
        db, w = get_db(), a.world_row(m["id"])
        spots = db.execute("SELECT * FROM map_places WHERE map_id = ? ORDER BY id", (m["id"],)).fetchall()
        if w is None:
            mid = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, settings, created_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                             (cid, title, twin(m["file"]), m["w"], m["h"], m["settings"], a.now())).lastrowid
            for r in spots:
                db.execute("INSERT INTO map_places (map_id, x, y, title, kind, article, note, hidden, cap, secret, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (mid, r["x"], r["y"], r["title"], r["kind"], r["article"], r["note"], r["hidden"], r["cap"], r["secret"], a.now()))
            a.veil_copy("map", m["id"], mid)
            return mid
        raw = WD.unzip(w["data"])
        miles = (json.loads(m["settings"] or "{}").get("mpp") or 0) * m["w"] or WD.split(raw)[0].get("miles") or 640
        keep = {k: v for k, v in json.loads(w["opts"] or "{}").items() if k == "seasons"}      # названия времён и слоёв — у своей карты
        mid, ids = a.world_new(cid, raw, title, w["style"], miles, [dict(r) for r in spots], opts=keep, **rel)
        a.veil_copy("map", m["id"], mid)
        if title == m["title"]:                    # всё то же, что на картинке, — рисовать заново не нужно
            pics = {k: {**p, "file": twin(p["file"]), "places": {str(ids[int(i)]): s for i, s in p["places"].items() if int(i) in ids}}
                    for k, p in json.loads(w["pics"] or "{}").items() if os.path.isfile(os.path.join(a.MAP_DIR, p["file"]))}
            db.execute("UPDATE map_worlds SET rev = ?, pics = ? WHERE map_id = ?", (w["rev"], json.dumps(pics, ensure_ascii=False), mid))
        return mid

    a.map_copy = copy_map

    @app.route("/map/<int:mid>/copy", methods=["POST"])
    @a.admin_required
    def map_copy(mid):
        m, cid = world_only(mid), request.form.get("cid", type=int)
        a.get_campaign(cid)
        new = a.map_copy(m, cid, m["title"] if cid != m["campaign_id"] else (m["title"][:71] + " (копия)"))
        a.bump(cid)
        get_db().commit()
        a.flash("Карта скопирована вместе с местами. Игрокам она пока не видна.", "ok")
        return redirect(url_for("campaign_map", cid=cid, m=new))

    @app.route("/map/<int:mid>/scrap", methods=["POST"])
    @a.admin_required
    def map_scrap(mid):
        """Обрывок карты → материал кампании; show=1 — сразу показать (кому: audience, uid — как в окне «Показать»)."""
        m, f, db = world_only(mid), request.form, get_db()
        up = request.files.get("file")
        name, kind = a.save_handout_file(up) if up and up.filename else (None, "Картинка не дошла.")
        if name is None or kind != "image":
            return {"ok": False, "error": kind if name is None else "Нужна картинка."}, 400
        title = " ".join((f.get("title") or "").split())[:120] or "Обрывок карты"
        hid = db.execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at) VALUES (?, ?, ?, 'image', ?, '', ?, ?)",
                         (m["campaign_id"], a.handout_session_default(m["campaign_id"]), title, name,
                          json.dumps(a.handout_replay({"allow": "1", "limit_mode": "none", "time_mode": "unlimited"})), a.now())).lastrowid
        a.bump(m["campaign_id"])
        db.commit()
        if f.get("show"):
            a.handout_show(hid)                    # показ и запись в журнал — те же, что у «Показать» в материалах
        return {"ok": True, "id": hid, "url": url_for("party", cid=m["campaign_id"]) + "#handouts"}

    @app.route("/map/<int:mid>/print")
    @a.login_required
    def map_print(mid):
        """Лист или плакат. Игрок печатает то, что ему открыто; Мастер — всю карту или глазами игроков."""
        m, admin = world_only(mid), a.is_admin()
        data, w = a.map_payload(m), a.world_row(mid) if admin else None
        eyes = admin and data["fog"]["mode"] != "open"
        spots = [p for p in data["places"] if not p.get("drawn") and not p["hidden"]]
        return render_template("map_print.html", m=m, c=a.get_campaign(m["campaign_id"]), src=data["src"], spots=spots, drawn=w is not None, labels={"all": a.labels_of(m, False), "eyes": a.labels_of(m)} if admin else {"all": a.labels_of(m)},
                               eyes=url_for("map_file", mid=mid, fog=data["fog"]["sig"]) if eyes else "", style=w["style"] if w is not None else "", styles=WD.STYLES,
                               season=data["drawn"]["season"] if w is not None else "", world=url_for("world_data", mid=mid) if w is not None else "")

    # ---------- живая карта на телевизоре (static/worldmap/live.js) ----------
    def alive(m):
        """Что оживить: адрес картинки «вода и туман», стиль и открытые вулканы; у загруженной карты — None."""
        w = a.world_row(m["id"])
        if w is None:
            return None
        cover, volc = a.fog_cover(m), []
        for v in WD.split(WD.unzip(w["data"]))[0].get("volcs") or []:
            x, y = float(v["x"]) / WD.MW, float(v["y"]) / WD.MH
            if 0 < x < 1 and 0 < y < 1 and (cover is None or cover[int(y * cover.shape[0]), int(x * cover.shape[1])] < .5):
                volc.append([round(x, 4), round(y, 4), float(v.get("r") or 46)])
        return {"src": url_for("map_alive", mid=m["id"], v=f"{w['rev']}-{a.fog_sig(m) or 'open'}"), "style": w["style"], "volc": volc}

    a.map_live = alive

    @app.route("/map/<int:mid>/alive.png")
    @a.login_required
    def map_alive(mid):
        """Красный — как далеко от берега (0 — суша, 255 — открытое море), зелёный — открыто игрокам. Под туманом воды нет: по ней угадали бы берег."""
        import numpy as np
        from PIL import Image, ImageFilter
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ? AND kind = 'world'", (mid,)).fetchone()
        w = a.world_of(mid) if m is not None else None
        if w is None:
            abort(404)
        if a.is_spectator() and not a.is_admin():
            scr = a.tv_screen_row()
            if not (scr["page"] == "map" and scr["arg"] == str(mid)):
                abort(403)
        else:
            a.get_map(mid)
        h = np.frombuffer(w.layers[:WD.N * 2], "<i2").reshape(WD.GH, WD.GW) / WD.HK - w.sea
        land, far = Image.fromarray((((h > 0) | (w.deep & (h < -WD.ROCK))) * 255).astype("uint8")), np.zeros(h.shape, "f4")      # под землёй скала — не вода
        for _ in range(15):                              # каждый шаг суша прирастает на клетку (4 единицы карты): сколько шагов не дошла — столько до берега
            far += np.asarray(land) == 0
            land = land.filter(ImageFilter.MaxFilter(3))
        far = np.asarray(Image.fromarray((far * 17).astype("uint8")).filter(ImageFilter.GaussianBlur(1.6)), "f4")
        cover = a.fog_cover(m)
        free = np.ones(h.shape, "f4") if cover is None else 1 - np.asarray(Image.fromarray(cover.astype("f4")).resize((WD.GW, WD.GH), Image.BILINEAR))
        free = np.where(free > .9, free, 0)
        out = io.BytesIO()
        Image.merge("RGB", [Image.fromarray(v.astype("uint8")) for v in (far * (free > 0), free * 255, free * 0)]).save(out, "PNG")
        resp = make_response(out.getvalue())
        resp.mimetype = "image/png"
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp

    app.jinja_env.globals["map_people"] = lambda cid: a.campaign_players(cid)
