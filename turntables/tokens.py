"""Токенатор: круглая фишка героя и НПС для поля (VTT) и боя.

Фишка делается из портрета сама, при загрузке: пока её не трогали, на поле — кадр портрета в круге с кольцом
стороны (static/vtt.js, .vt-face). Решение Мастера 20.12.2026: кадр фишки правится просто — подвинуть, увеличить,
уменьшить. Кадр фишки свой, от кадра портрета не зависит: на портрете может быть герой во весь рост, а на фишке —
только лицо. Мастер 20.12.2026: фишка правится только в окне поля, не в редакторе — кнопка «Кадр фишки» у выбранной
фишки (Мастер — в панели справа, игрок — в карточке своей фишки). Окно (static/token-edit.js) берёт исходник портрета,
сервер вырезает квадрат и хранит маленькую картинку 256 px рядом с портретом (portraits/<портрет>.tok<hex>.webp).
Новый портрет — фишка снова по портрету.

Кто правит: фишку героя — владелец и Мастер, фишку НПС — Мастер.
Подключение: SCHEMA — в init_db (app.py), install(a) — в конце app.py; vtt.py берёт картинку фишки через a.token_url.
"""
import os
import re
import secrets

from flask import abort, request, url_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS tokens (               -- фишки героев и НПС: свой кадр из исходника портрета
    kind      TEXT NOT NULL,                       -- pc | npc
    ref_id    INTEGER NOT NULL,
    portrait  TEXT NOT NULL,                       -- для какого портрета сделана: новый портрет — фишка снова по портрету
    file      TEXT NOT NULL,                       -- картинка фишки в portraits/
    crop      TEXT NOT NULL DEFAULT '',            -- кадр «x,y,s» — доли исходника
    PRIMARY KEY (kind, ref_id)
);
"""
SIDE = 256
TABLE = {"pc": "characters", "npc": "npcs"}
TOKEN_RE = re.compile(r"\.tok[0-9a-f]+\.webp$")


def portrait_of_token(name):
    """«pc3-ab12cd34.tok9f8e7d.webp» → «pc3-ab12cd34.webp» (для проверки загадки в /portraits)."""
    return TOKEN_RE.sub(".webp", name) if TOKEN_RE.search(name or "") else ""


def parse_crop(form):
    try:
        x, y, s = (float(form.get(k, "")) for k in ("crop_x", "crop_y", "crop_s"))
    except ValueError:
        return None
    if not (0 < s <= 1.0001 and -0.0001 <= x <= 1 and -0.0001 <= y <= 1):
        return None
    return max(0.0, x), max(0.0, y), min(1.0, s)


def install(a):
    app, get_db = a.app, a.get_db

    def row(kind, ref_id):
        return get_db().execute("SELECT * FROM tokens WHERE kind = ? AND ref_id = ?", (kind, ref_id)).fetchone()

    def token_url(kind, ref_id, portrait):
        """Картинка фишки: своя, если сделана для этого портрета, иначе сам портрет; без портрета — ""."""
        if not portrait:
            return ""
        r = row(kind, ref_id)
        name = r["file"] if r and r["portrait"] == portrait else portrait
        return url_for("portrait_file", name=name)

    def token_info(kind, ref_id, portrait, pcrop=""):
        """Для окна «Кадр фишки» на поле: адрес исходника, кадр фишки (или портрета — pcrop), есть ли своя фишка."""
        r = row(kind, ref_id)
        own = bool(r and r["portrait"] == portrait)
        return {"own": own, "crop": r["crop"] if own else "", "img": token_url(kind, ref_id, portrait),
                "src": url_for("portrait_file", name=a.portrait_orig(portrait)) if portrait else "",
                "fallback": url_for("portrait_file", name=portrait) if portrait else "",
                "url": url_for("token_save", kind=kind, ref_id=ref_id), "pcrop": pcrop or ""}

    a.token_url = token_url
    a.token_info = token_info

    def remove(name):
        if name and TOKEN_RE.search(name):
            path = os.path.join(a.PORTRAIT_DIR, os.path.basename(name))
            if os.path.isfile(path):
                os.remove(path)

    @app.route("/token/<kind>/<int:ref_id>", methods=["POST"])
    @a.login_required
    def token_save(kind, ref_id):
        """Сохранить кадр фишки (crop_x, crop_y, crop_s — доли исходника) или action=reset — снова по портрету."""
        if kind not in TABLE:
            abort(404)
        db = get_db()
        if kind == "pc":
            ch = a.get_character(ref_id)
            if not a.can_edit(ch):
                abort(403)
            portrait, camp_id = ch["portrait"], ch["campaign_id"]
        else:
            if not a.is_admin():
                abort(403)
            r = db.execute("SELECT portrait, campaign_id FROM npcs WHERE id = ?", (ref_id,)).fetchone()
            if r is None:
                abort(404)
            portrait, camp_id = r["portrait"], r["campaign_id"]
        if not portrait:
            return {"ok": False, "error": "Сначала загрузите портрет."}, 400
        old = row(kind, ref_id)
        if request.form.get("action") == "reset":
            db.execute("DELETE FROM tokens WHERE kind = ? AND ref_id = ?", (kind, ref_id))
            db.commit()
            remove(old["file"] if old else "")
            return {"ok": True, "img": token_url(kind, ref_id, portrait), "own": False}
        crop = parse_crop(request.form)
        if crop is None:
            return {"ok": False, "error": "Не понял кадр фишки."}, 400
        try:
            from PIL import Image, ImageOps
            path = os.path.join(a.PORTRAIT_DIR, a.portrait_orig(portrait))
            if not os.path.isfile(path):
                path = os.path.join(a.PORTRAIT_DIR, os.path.basename(portrait))
            src = ImageOps.exif_transpose(Image.open(path))
            src = src.convert("RGBA" if "A" in src.getbands() or src.mode == "P" else "RGB")
            w, h = src.size
            side = max(8, min(int(round(crop[2] * w)), w, h))
            x = max(0, min(int(round(crop[0] * w)), w - side))
            y = max(0, min(int(round(crop[1] * h)), h - side))
            img = src.crop((x, y, x + side, y + side)).resize((SIDE, SIDE), Image.LANCZOS)
            name = f"{portrait[:-5]}.tok{secrets.token_hex(3)}.webp"
            img.save(os.path.join(a.PORTRAIT_DIR, name), "WEBP", quality=86)
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "Не удалось сделать фишку из портрета."}, 400
        db.execute("INSERT INTO tokens (kind, ref_id, portrait, file, crop) VALUES (?, ?, ?, ?, ?)"
                   " ON CONFLICT(kind, ref_id) DO UPDATE SET portrait = excluded.portrait, file = excluded.file, crop = excluded.crop",
                   (kind, ref_id, portrait, name, ",".join(f"{v:.5f}" for v in crop)))
        if camp_id:             # поле перерисует фишку
            db.execute("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (camp_id,))
        db.commit()
        if old and old["file"] != name:
            remove(old["file"])
        return {"ok": True, "img": url_for("portrait_file", name=name), "own": True}
