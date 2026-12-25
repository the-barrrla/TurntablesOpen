"""Картинка вещи: значок из набора или своя картинка (Мастер 22.12.2026).

«Сделай ещё простенькие векторные значки, которые можно будет выбирать вместо картинок загружаемых: выбрать из списка,
искать по названию. Своим вещам игроки ставят, да».

У вещи одна картинка, она лежит в данных вещи и ездит вместе с ней: добыча → сумка → общий сундук, прилавок → покупатель.
  data["img"]      — "i:<id>" (значок, static/item-icons.json, рисунки — tools/item_icons.py) или "p<hex>" (своя картинка);
  data["img_gm"]   — поставил Мастер: игрок не меняет;
  data["true_img"] — «Настоящая» у неопознанной вещи: видит только Мастер (items_plus.HIDDEN_KEYS), после опознания
                     становится обычной (items_plus.unveil).
Что показать (pic): своя картинка вещи → главное открытое фото этой вещи из справочника (у неопознанной — нет: выдало бы,
что это) → None, тогда остаётся прежний значок вида.

Файлы — рядом с фото справочника: DATA_DIR/media/p<hex>.f|v|s.webp (media.save_image). Отдаёт /item-pic/f/<имя>: Мастеру,
тому, кто загрузил, и тем, кто видит саму вещь; «Настоящую» игроку не отдаёт, даже если адрес известен.
Разметка — templates/_item_pic.html, окно выбора — static/item-pic.js, вид — static/item-pic.css.
Подключение: SCHEMA — в init_db (app.py), install(a) — после media.install.
"""
import json
import os
import re
import shutil

from flask import abort, g, has_request_context, render_template, request, send_from_directory, url_for
from markupsafe import Markup

from turntables import inventory

SCHEMA = """
CREATE TABLE IF NOT EXISTS item_pics (            -- свои картинки вещей (turntables/item_pics.py)
    base       TEXT PRIMARY KEY,                   -- имя файлов без окончания: p<hex>
    user_id    INTEGER,                            -- кто загрузил
    created_at TEXT NOT NULL
);
"""
NAME_RE = re.compile(r"^(p[0-9a-f]{10})\.([fvs])\.webp$")
KEEP_DAYS = 60          # картинка, которой больше нет ни у одной вещи, живёт ещё столько: действие могут отменить

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "item-icons.json"), encoding="utf-8") as _f:
    ICONS = {i["id"]: i["n"] for i in json.load(_f)["icons"]}


def install(a):
    app, get_db = a.app, a.get_db
    a.TV_OPEN_ENDPOINTS.update(("item_pic_file", "media_file"))          # телевизор показывает картинки вещей: права проверяют сами адреса

    # ---------- что показать ----------
    def bases():
        """Свои картинки, которые есть на этом сайте: у вещи из чужой копии файла может не быть."""
        if "_ip_bases" not in g:
            g._ip_bases = {r["base"]: r["user_id"] for r in get_db().execute("SELECT base, user_id FROM item_pics")}
        return g._ip_bases

    def ref_photos():
        """Главное открытое фото каждой вещи справочника: {id вещи: имя файлов}."""
        if "_ip_ref" not in g:
            g._ip_ref = {}
            for r in get_db().execute("SELECT target, base FROM media WHERE visible = 1 AND (target LIKE 'ref:weapons:%' OR target LIKE 'ref:armor:%'"
                                      " OR target LIKE 'ref:gear:%') ORDER BY pos, id"):
                g._ip_ref.setdefault(r["target"].split(":", 2)[2], r["base"])
        return g._ip_ref

    def good(v):
        return isinstance(v, str) and (v[2:] in ICONS if v.startswith("i:") else v in bases())

    def urls(endpoint, base):
        return {k: url_for(endpoint, name=f"{base}.{k}.webp") for k in "svf"}

    def pic(data):
        """Картинка вещи глазами игроков: {"i": адрес значка} | {"s", "v", "f": адреса картинки} | None."""
        d = data or {}
        v = d.get("img")
        if v and good(v):
            return {"i": f"{a.asset('item-icons.svg')}#it-{v[2:]}"} if v.startswith("i:") else urls("item_pic_file", v)
        base = None if d.get("unid") else ref_photos().get(d.get("mid")) or ref_photos().get(d.get("srd"))
        if base:
            return urls("media_file", base)
        ic = None if d.get("unid") else (inventory.GEAR.get(d.get("srd") or "") or {}).get("icon")          # еда из справочника — со своим значком
        return {"i": f"{a.asset('item-icons.svg')}#it-{ic}"} if ic in ICONS else None

    def tile(it, fallback, where="", edit=False):
        """Место картинки в строке вещи. where: item | loot | good; edit — этот зритель может её менять."""
        d = it["data"]
        p, admin = pic(d), a.is_admin()
        edit = bool(edit and where and (admin or not d.get("img_gm")))
        ctx = None
        if edit or (p and "f" in p):
            ctx = {"w": where, "id": it["id"], "n": it["name"]}
            if p and "f" in p:
                ctx["f"] = p["f"]
            if edit:
                ctx.update(e=1, img=d.get("img") or "", ic=fallback)
                if admin and d.get("unid"):
                    ctx.update(u=1, t=d.get("true_img") or "")
        return Markup(render_template("_item_pic.html", p=p, fallback=fallback, ctx=ctx, name=it["name"], edit=edit))

    app.jinja_env.globals.update(item_pic=pic, item_tile=tile)
    a.item_pic, a.item_tile = pic, tile
    from turntables import loot_cards
    loot_cards.PIC = lambda data: pic(data) if has_request_context() else None      # карты считают и без страницы

    # ---------- кто что может поставить ----------
    def may_use(v, old):
        """Значок — любой; картинку — Мастер, тот, кто её загрузил, или она уже стоит на этой вещи."""
        return v == old or (good(v) and (v.startswith("i:") or a.is_admin() or bases().get(v) == a.current_user()["id"]))

    def put(data, slot, v):
        """Поставить (v) или убрать ("") картинку в данных вещи. → удалось ли."""
        admin = a.is_admin()
        if not admin and (slot != "img" or data.get("img_gm")):
            return False
        if slot == "true_img" and not data.get("unid"):
            return False
        if v and not may_use(v, data.get(slot)):
            return False
        if v:
            data[slot] = v
        else:
            data.pop(slot, None)
        if slot == "img":
            data.pop("img_gm", None)
            if admin and v:
                data["img_gm"] = True
        return True

    def take(get, data, prefix=""):
        """Картинка из полей формы вещи («+ Предмет», «В общую добычу», прилавок). Полей нет — ничего не меняется."""
        for slot in ("img", "true_img"):
            v = get(prefix + slot)
            if v is not None and v != (data.get(slot) or ""):
                put(data, slot, v)

    a.item_pic_take = take

    # ---------- файлы ----------
    def shown_in():
        """Где лежат вещи: (данные, id кампании) — всё, что могут увидеть игроки."""
        return ("SELECT i.data AS data, c.campaign_id AS cid FROM items i JOIN characters c ON c.id = i.owner_id WHERE i.owner_kind = 'pc' AND i.data LIKE :v",
                "SELECT data, campaign_id AS cid FROM loot WHERE data LIKE :v",
                "SELECT x.data AS data, s.campaign_id AS cid FROM shop_goods x JOIN shops s ON s.id = x.shop_id WHERE s.status = 'open' AND x.data LIKE :v",
                "SELECT x.data AS data, u.campaign_id AS cid FROM auction_lots x JOIN auctions u ON u.id = x.auction_id WHERE u.status = 'open' AND (u.catalog = 1 OR x.status != 'wait') AND x.data LIKE :v")

    def can_see(base):
        if a.is_admin() or bases().get(base) == a.current_user()["id"]:
            return True
        for sql in shown_in():
            for r in get_db().execute(sql, {"v": f'%"{base}"%'}):
                if json.loads(r["data"] or "{}").get("img") == base and (a.is_spectator() or a.can_see_campaign(r["cid"])):
                    return True
        return False

    @app.route("/item-pic/f/<name>")
    @a.login_required
    def item_pic_file(name):
        m = NAME_RE.match(name or "")
        if not m or m.group(1) not in bases() or not can_see(m.group(1)):
            abort(404)
        resp = send_from_directory(a.media_dir, name, mimetype="image/webp", max_age=86400)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    def sweep(db):
        """Картинки, которых давно нет ни у одной вещи и ни в одной отмене, убираются с диска."""
        old = db.execute("SELECT base FROM item_pics WHERE created_at < datetime('now', 'localtime', ?)", (f"-{KEEP_DAYS} days",)).fetchall()
        for r in old:
            like = (f"%{r['base']}%",)
            if any(db.execute(f"SELECT 1 FROM {t} WHERE {c} LIKE ? LIMIT 1", like).fetchone()
                   for t, c in (("items", "data"), ("loot", "data"), ("shop_goods", "data"), ("auction_lots", "data"), ("log_entries", "undo"), ("log_entries", "redo"))):
                continue
            db.execute("DELETE FROM item_pics WHERE base = ?", (r["base"],))
            a.media_remove_files(r["base"])

    def frame(name):
        try:
            return min(100, max(0, float(request.form.get(name, "")))) / 100
        except ValueError:
            return .5

    @app.route("/item-pic", methods=["POST"])
    @a.login_required
    def item_pic_upload():
        """Своя картинка: file — новая; base — та же с другим кадром. cx, cy — где стоит квадрат кадра, 0–100. → имя картинки."""
        if a.is_spectator():
            abort(403)
        db, center = get_db(), (frame("cx"), frame("cy"))
        file, base = request.files.get("file"), request.form.get("base", "")
        if file and file.filename:
            try:
                new, _size = a.media_save_image(file, "p", center)
            except ValueError as e:
                return {"ok": False, "error": str(e)}, 400
        elif base in bases() and can_see(base):
            new = recrop(base, center)
        else:
            return {"ok": False, "error": "Выберите картинку."}, 400
        db.execute("INSERT INTO item_pics (base, user_id, created_at) VALUES (?, ?, ?)", (new, a.current_user()["id"], a.now()))
        sweep(db)
        db.commit()
        return {"ok": True, "v": new}

    def recrop(base, center):
        """Тот же рисунок с другим кадром — под новым именем: прежний квадрат уже в памяти браузеров."""
        import secrets

        from PIL import Image, ImageOps
        new, path = "p" + secrets.token_hex(5), lambda b, k: os.path.join(a.media_dir, f"{b}.{k}.webp")
        for k in "fv":
            shutil.copyfile(path(base, k), path(new, k))
        with Image.open(path(new, "f")) as src:
            ImageOps.fit(src, (256, 256), Image.LANCZOS, centering=center).save(path(new, "s"), "WEBP", quality=84)
        return new

    # ---------- поставить картинку вещи, которая уже есть ----------
    @app.route("/item-pic/set", methods=["POST"])
    @a.login_required
    def item_pic_set():
        """w — где вещь (item | loot | good), id — какая; img и true_img — что поставить ("" — убрать)."""
        f, db = request.form, get_db()
        where, iid = f.get("w"), f.get("id", type=int) or 0
        if where == "item":
            row, ch = a.get_item(iid)
            cid, table = ch["campaign_id"], "items"
        elif where in ("loot", "good", "lot"):
            if not a.is_admin():
                abort(403)
            table = {"loot": "loot", "good": "shop_goods", "lot": "auction_lots"}[where]
            row = db.execute("SELECT * FROM loot WHERE id = ?" if where == "loot" else
                             "SELECT x.*, u.campaign_id FROM auction_lots x JOIN auctions u ON u.id = x.auction_id WHERE x.id = ?" if where == "lot" else
                             "SELECT x.*, s.campaign_id FROM shop_goods x JOIN shops s ON s.id = x.shop_id WHERE x.id = ?", (iid,)).fetchone()
            if row is None:
                abort(404)
            cid = row["campaign_id"]
        else:
            abort(400)
        data = json.loads(row["data"] or "{}")
        if data.get("torn"):
            return {"ok": False, "error": "На обрывке уже есть картинка: сама карта."}, 400
        if a.book_locked(data):
            return {"ok": False, "error": "У книги своя обложка: откройте «Книги»."}, 400
        for slot in ("img", "true_img"):
            v = f.get(slot)
            if v is not None and v != (data.get(slot) or "") and not put(data, slot, v):
                return {"ok": False, "error": "Эту картинку поставил Мастер." if data.get("img_gm") and not a.is_admin() else "Такой картинки нет."}, 403
        db.execute(f"UPDATE {table} SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), iid))
        a.bump(cid)
        db.commit()
        return {"ok": True}
