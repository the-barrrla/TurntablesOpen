"""Наборы снаряжения («Набор священника», «Набор путешественника» и другие): состав и распаковка.

Состав — в справочнике (static/equipment.json, у набора contents: [[id вещи, сколько], …]). Целый набор лежит у героя
одной строкой; «Распаковать» кладёт вместо него вещи по отдельности, и их можно тратить, отдавать, выбрасывать.
Вещь, которая у героя уже есть (те же свечи из справочника), не появляется второй строкой — к ней прибавляется количество.
Вес не меняется: вещи набора весят столько же, сколько он сам.

Как набор попадает к герою и где его распаковать:
- стартовое снаряжение класса — раскладывается само при сохранении героя (turntables/starting_equipment.grant);
- «+ Предмет» — переключатель «Сразу разложить по сумке отдельными вещами» (templates/_item_dialog.html → item_add);
- общая добыча, «Выдать герою», общий делёж, таблицы случайностей — набор приходит целым: строка с «Распаковать»
  (templates/_hero_inventory.html, templates/_inventory.html), в уведомлении — подсказка, что его можно распаковать;
- в сундуке отряда Мастер может «Разложить в сундуке», чтобы раздать вещи разным героям (templates/party.html).

«Вернуть набор» во всплывашке после распаковки отменяет именно её, если вещи с тех пор никто не трогал.
Окно распаковки и всплывашки — static/packs.js, стили — static/packs.css.
"""
import json
from datetime import datetime, timedelta

from flask import abort, flash, jsonify, redirect, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import inventory as I

MERGE_KINDS = ("gear", "consumable", "ammo", "tool", "treasure", "other")
ICONS = {"weapon": "u-combat", "armor": "u-shield", "shield": "u-shield", "consumable": "u-potion", "magic": "u-magic",
         "treasure": "u-gem", "ammo": "u-combat", "tool": "u-wrench", "gear": "u-backpack"}
NEW_HOURS = 12      # столько часов у пришедшего набора метка «новое»
HINT = " — нажмите «Распаковать» в инвентаре, чтобы разложить вещи по отдельности."


def contents_of(data):
    """Состав набора по данным предмета (data.srd) или по id справочника: [(id, сколько)] или пустой список."""
    ident = data.get("srd") if isinstance(data, dict) else data
    g = I.GEAR.get(ident or "")
    return [(i, int(q)) for i, q in g["contents"]] if g and g.get("contents") else []


def hint(texts):
    """Подсказка в уведомление «Мастер выдал …»: если среди выданного есть целый набор."""
    names = [g["name"] for g in I.GEAR.values() if g.get("contents")]
    return HINT if any(n in t for t in texts for n in names) else ""


def _forms(ident, qty):
    """Строка предмета из справочника, как при выборе в «+ Предмет»: (name, kind, qty, weight, data)."""
    form = I.catalog_form(I.GEAR[ident]["name"])
    form["qty"] = str(qty)
    return I.clean_item(MultiDict(form))


def _icon(name, kind):
    from turntables.items_plus import light_minutes
    return "u-torch" if light_minutes(name) else ICONS.get(kind, "u-chest")


def _mergeable(row, ident, name, kind):
    d = row["data"]
    return (d.get("srd") == ident and row["name"] == name and row["kind"] == kind and kind in MERGE_KINDS
            and not d.get("unid") and not d.get("magic") and not d.get("mid") and not d.get("daily") and not d.get("made") and not d.get("made_d"))


_fmt = I.weight_text


def view(it, items=()):
    """Что показать у целого набора: состав строками (для окна распаковки и сундука) или None, если это не набор.
    items — вещи владельца: у строки состава отмечено, сколько такой вещи уже есть («у вас уже 2 → станет 12»)."""
    cont = contents_of(it.get("data") or {})
    if not cont:
        return None
    times = max(1, int(it.get("qty") or 1))
    lines = []
    for ident, q in cont:
        name, kind, _, weight, _ = _forms(ident, 1)
        have = next((o for o in items if o.get("id") != it.get("id") and _mergeable(o, ident, name, kind)), None)
        n = q * times
        lines.append({"id": ident, "name": name, "qty": n, "icon": _icon(name, kind),
                      "weight": _fmt(weight * n) + " фнт." if weight else "—",
                      "have": have["qty"] if have else 0, "url": url_for("equipment_detail", ident=ident)})
    merges = sum(1 for ln in lines if ln["have"])
    recent = (datetime.now() - timedelta(hours=NEW_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    return {"name": it["name"], "kinds": len(lines), "lines": lines, "merges": merges, "times": times,
            "new": (it.get("created_at") or "") >= recent,
            "weight": _fmt((it.get("weight") or 0) * times),
            "text": " · ".join(ln["name"] + (f" ×{ln['qty']}" if ln["qty"] > 1 else "") for ln in lines)}


def packs_first(items):
    """«В сумке»: целые наборы — первыми, чтобы «Распаковать» было видно сразу; остальное — в прежнем порядке."""
    return sorted(items, key=lambda i: not contents_of(i.get("data") or {}))


def unpack_rows(db, a, owner_id, pack_row, snap):
    """Раскладывает набор героя: строки состава — новыми записями или прибавкой к тем, что уже есть.
    Возвращает (новые id, {id: сколько прибавлено})."""
    data = json.loads(pack_row["data"] or "{}")
    times = max(1, pack_row["qty"])
    have = a.load_items(owner_id)
    fresh, merged = [], {}
    snap.item(pack_row["id"])
    for ident, q in contents_of(data):
        name, kind, _, weight, d = _forms(ident, q * times)
        row = next((o for o in have if o["id"] != pack_row["id"] and _mergeable(o, ident, name, kind)), None)
        if row:
            snap.item(row["id"])
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (q * times, row["id"]))
            merged[row["id"]] = merged.get(row["id"], 0) + q * times
            continue
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                         " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                         (owner_id, name, kind, q * times, weight, json.dumps(d, ensure_ascii=False),
                          pack_row["sort"], a.now())).lastrowid
        snap._add(f"item:{iid}", None)
        fresh.append(iid)
    db.execute("DELETE FROM items WHERE id = ?", (pack_row["id"],))
    return fresh, merged


UNPACK = "unpack"      # пометка в снимке записи лога: это распаковка набора, её отменяет «Вернуть набор»


def mark_unpack(raw):
    """Снимок распаковки с пометкой (в первой строке снимка: остальным читателям снимка она не мешает)."""
    rows = json.loads(raw or "[]")
    if not rows:
        return raw
    rows[0]["why"] = UNPACK
    return json.dumps(rows, ensure_ascii=False)


def is_unpack(raw):
    return any(row.get("why") == UNPACK for row in json.loads(raw or "[]"))


def install(a):
    app, get_db = a.app, a.get_db

    def plural(n, one, few, many):
        return a.plural_filter(n, one, few, many)

    def things(n):
        return f"{n} {plural(n, 'вещь', 'вещи', 'вещей')}"

    def reply(ch, text, fresh=(), merged=None, undo=None, error=None):
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(ok=not error, error=error or "", message=text or "", fresh=list(fresh),
                           merged={str(k): v for k, v in (merged or {}).items()}, undo=undo or "")
        return a.item_back(ch, error=error, ok=text)

    app.jinja_env.globals["pack_view"] = view
    app.jinja_env.globals["packs_first"] = packs_first

    @app.route("/item/<int:iid>/unpack", methods=["POST"])
    @a.login_required
    def item_unpack(iid):
        row, ch = a.get_item(iid)          # 404 / 403 — как у остальных действий с предметом
        if not contents_of(json.loads(row["data"] or "{}")):
            return reply(ch, None, error="Это не набор — раскладывать нечего.")
        db, snap = get_db(), a.Snapshot()
        fresh, merged = unpack_rows(db, a, ch["id"], row, snap)
        n = len(fresh) + len(merged)
        text = f"«{row['name']}» разложен: {things(n)} в сумке"
        eid = a.log_event(ch["campaign_id"], f"{ch['name']}: {text}", kind="item", undo=mark_unpack(snap.dump()), **a.hero_only(ch))
        db.commit()
        return reply(ch, text[0].upper() + text[1:] + ".", fresh, merged,
                     url_for("pack_unpack_undo", eid=eid) if eid else "")

    @app.route("/pack-undo/<int:eid>", methods=["POST"])
    @a.login_required
    def pack_unpack_undo(eid):
        """«Вернуть набор»: отменяет одну распаковку, если с тех пор никто не трогал её вещи."""
        db = get_db()
        e = db.execute("SELECT * FROM log_entries WHERE id = ?", (eid,)).fetchone()
        if e is None or not is_unpack(e["undo"]):          # только распаковка: любую другую запись так не отменить
            abort(404)
        a.get_campaign(e["campaign_id"])
        if not a.is_admin() and e["user_id"] != a.current_user()["id"]:
            abort(403)
        keys = {it["k"] for it in json.loads(e["undo"])}
        later = db.execute("SELECT undo FROM log_entries WHERE campaign_id = ? AND sort > ? AND undo IS NOT NULL AND undone = 0",
                           (e["campaign_id"], e["sort"])).fetchall()
        if e["undone"] or any(keys & {it["k"] for it in json.loads(r["undo"])} for r in later):
            msg = "Набор уже не вернуть: его вещи успели поменять. Отмените изменения в логе по порядку."
            if request.headers.get("X-Requested-With") == "fetch":
                return jsonify(ok=False, error=msg), 409
            flash(msg, "error")
            return redirect(request.referrer or url_for("index"))
        if not e["gm_only"]:
            a.notify_changed(e["undo"], [f"↶ Отменено: {e['text']}"])
        after = a.capture_like(e["undo"])
        a.restore_snapshot(e["undo"])
        db.execute("UPDATE log_entries SET undone = 1, redo = ? WHERE id = ?", (after, e["id"]))
        a.log_event(e["campaign_id"], f"↶ Отменено: {e['text']}", kind="undo", gm_only=bool(e["gm_only"]), private_to=e["private_to"])
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(ok=True, message="Набор снова целый и лежит в сумке.")
        flash("Набор снова целый и лежит в сумке.", "ok")
        return redirect(request.referrer or url_for("index"))

    def add_unpacked(ch, qty, data):
        """«+ Предмет» с «Сразу разложить»: вместо строки набора — его вещи (с прибавкой к тем, что уже есть)."""
        db, snap = get_db(), a.Snapshot()
        sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
        name = I.GEAR[data["srd"]]["name"]
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                         " VALUES ('pc', ?, ?, 'gear', ?, ?, ?, ?, ?)",
                         (ch["id"], name, max(1, qty), I.GEAR[data["srd"]].get("weight") or 0,
                          json.dumps(data, ensure_ascii=False), sort, a.now())).lastrowid
        row = db.execute("SELECT * FROM items WHERE id = ?", (iid,)).fetchone()
        fresh, merged = unpack_rows(db, a, ch["id"], row, snap)
        snap.items = [x for x in snap.items if x["k"] != f"item:{iid}"]     # строки набора не было до действия
        n = len(fresh) + len(merged)
        text = f"добавлен «{name}»" + (f" ×{qty}" if qty > 1 else "") + f" — сразу разложен: {things(n)} в сумке"
        a.item_log(ch, text, snap)
        db.commit()
        return reply(ch, f"«{name}» разложен: {things(n)} в сумке.", fresh, merged)

    a.pack_add_unpacked = add_unpacked

    @app.route("/campaign/<int:cid>/loot/<int:lid>/unpack", methods=["POST"])
    @a.admin_required
    def loot_unpack(cid, lid):
        """Сундук отряда: набор раскладывается на отдельные вещи — их можно раздать разным героям."""
        a.get_campaign(cid)
        db = get_db()
        row = db.execute("SELECT * FROM loot WHERE id = ? AND campaign_id = ?", (lid, cid)).fetchone()
        if row is None:
            return a.loot_back(cid)
        cont = contents_of(json.loads(row["data"] or "{}"))
        if not cont:
            flash("Это не набор — раскладывать нечего.", "error")
            return a.loot_back(cid)
        if db.execute("SELECT 1 FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone():
            flash("Идёт совместный раздел добычи: разложить набор можно после него.", "error")
            return a.loot_back(cid)
        snap, times = a.Snapshot(), max(1, row["qty"])
        snap.row("loot", lid)
        pool = [dict(r) for r in db.execute("SELECT * FROM loot WHERE campaign_id = ? AND id != ?", (cid, lid))]
        for ident, q in cont:
            name, kind, _, weight, d = _forms(ident, q * times)
            same = next((r for r in pool if r["name"] == name and r["kind"] == kind and kind in MERGE_KINDS
                         and json.loads(r["data"] or "{}").get("srd") == ident
                         and not json.loads(r["data"] or "{}").get("unid")), None)
            if same:
                snap.row("loot", same["id"])
                db.execute("UPDATE loot SET qty = qty + ? WHERE id = ?", (q * times, same["id"]))
                continue
            nid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (cid, name, kind, q * times, weight, json.dumps(d, ensure_ascii=False), a.now())).lastrowid
            snap._add(f"row:loot:{nid}", None)
        db.execute("DELETE FROM loot WHERE id = ?", (lid,))
        a.log_event(cid, f"Мастер раскладывает в сундуке «{row['name']}»" + (f" ×{times}" if times > 1 else "")
                    + f": {things(len(cont))}", kind="item", undo=snap.dump())
        db.commit()
        flash(f"«{row['name']}» разложен в сундуке: {things(len(cont))}. Их можно раздать разным героям.", "ok")
        return a.loot_back(cid)
