"""Поле: спасброски по области — одним списком рядом с картой.

Сам список, броски и «Применить» — те же, что на «Отряде» (turntables/group_saves.py); здесь — его вид для поля и связь с областью:
  a.vtt_area_cover(cid, id)  — укрытие каждого задетого от точки начала области: сайт сам прибавит его к спасброску Ловкости;
  a.vtt_area_done(cid, id)   — область применена: мгновенная убирается с поля, длящаяся остаётся зоной.
«Спасброски без заклинателя» (ловушка, обвал, взрыв бочки): Мастер задаёт спасбросок, Сл и урон прямо у области.

Подключается из turntables/vtt.py после vtt_aoe: install(a, K).
"""
import json
import re

from flask import render_template, request

from turntables import combat_rules as CR
from turntables import homebrew as HB
from turntables.group_saves import AB_NAME


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def area(cid, sid):
        """(поле, строка области), если область стоит на поле этой кампании."""
        row = get_db().execute("SELECT s.* FROM vtt_shapes s JOIN campaign_maps m ON m.id = s.map_id WHERE s.id = ? AND s.layer = 'aoe' AND m.campaign_id = ?",
                               (sid, cid)).fetchone() if sid else None
        return (get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (row["map_id"],)).fetchone(), row) if row else (None, None)

    def cover(cid, sid):
        m, row = area(cid, sid)
        if row is None:
            return {}
        return {h["key"]: h["cover"]["ac"] for h in K.aoe_hits(m, a.get_campaign(cid), row, "gm") if h["key"] and (h.get("cover") or {}).get("ac")}

    def done(cid, sid):
        m, row = area(cid, sid)
        if row is None or not a.is_admin() and row["owner_id"] != a.current_user()["id"]:
            return
        p = jload(row["props"])
        before, name = {f"s{row['id']}": dict(row)}, p.get("name") or "область"
        zone = K.aoe_zone(p)
        if zone:                              # длящееся заклинание: предложенная игроком область становится зоной
            if not p.pop("proposed", None):
                return
            p["zone"] = zone
            get_db().execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), row["id"]))
            after = {f"s{row['id']}": dict(row, props=json.dumps(p, ensure_ascii=False))}
        else:
            get_db().execute("DELETE FROM vtt_shapes WHERE id = ?", (row["id"],))
            after = {f"s{row['id']}": None}
        K.aoe_forget(m["id"])
        K.write_op(m, "edit", [], before, after, f"Область «{name}» применена")

    a.vtt_area_cover, a.vtt_area_done = cover, done

    base_extras = K.play_extras

    def extras(out, m, c, role, uid, args, full):
        base_extras(out, m, c, role, uid, args, full)
        if role == "gm":                      # какие списки открыты: браузер сам возьмёт их, когда что-то изменится
            out["gs"] = [r["id"] for r in get_db().execute("SELECT id FROM group_saves WHERE campaign_id = ? AND status = 'open' ORDER BY id", (c["id"],))]

    K.play_extras = extras

    @app.route("/map/<int:mid>/saves")
    @a.admin_required
    def vtt_saves(mid):
        m, c = K.gm_field(mid)
        return render_template("_vtt_saves.html", c=c)

    @app.route("/map/<int:mid>/saves", methods=["POST"])
    @a.admin_required
    def vtt_saves_ask(mid):
        """Спасброски без заклинателя: область, спасбросок, Сл, урон костями (его Мастер впишет в списке) или уже числом."""
        m, c = K.gm_field(mid)
        f = request.form
        _, row = area(c["id"], f.get("id", type=int))
        if row is None or row["map_id"] != mid:
            return K.fail("Область не найдена. Возможно, её уже убрали.", 409, "gone")
        ab, dc, dice, dt = f.get("ab"), f.get("dc", type=int), re.sub(r"\s+", "", f.get("dice") or "").lower().replace("d", "к"), f.get("dt")
        if ab not in AB_NAME or not dc or not 1 <= dc <= 40:
            return K.fail("Впишите Сл спасброска: от 1 до 40.")
        if dice and (not re.fullmatch(HB.DICE_RE, dice) or dt not in CR.DTYPE_RU):
            return K.fail("Урон — костями или числом: 8к6, 2к10+4, 15.")
        keys = [h["key"] for h in K.aoe_hits(m, c, row, "gm") if h["key"]]
        if not keys:
            return K.fail("В области никого, кто бросает спасброски: врагов сперва поставьте в бой.", 409, "empty")
        name = jload(row["props"]).get("name") or "Область"
        gid, text = a.group_save_create(c["id"], "", "", name, ab, dc, f.get("half") == "1", [], "", "", keys, False,
                                        need=[{"dice": dice, "dt": dt}] if dice else (), area=row["id"])
        a.log_event(c["id"], f"{name} — {text}", kind="combat", gm_only=True)
        get_db().commit()
        return K.done(m, c, f.get("since", type=int), id=gid)
