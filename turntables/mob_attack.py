"""Атаки толпы (Руководство Мастера, гл. 8): N одинаковых врагов бьют одну цель — сколько попадёт, без бросков и критов.

Настройка кампании «Атаки толпы» (раздел «Дополнительные правила Руководства Мастера»), по умолчанию выключена.
Видит только Мастер: инструмент в бою под панелью хода. Кости не бросаются — сайт только считает по таблице.
"""
import json
import re

from flask import jsonify, request

# нужный бросок к20 → сколько атакующих дают одно попадание (таблица «Атаки толпы»)
TABLE = ((5, 1), (12, 2), (14, 3), (16, 4), (18, 5), (19, 10), (20, 20))
DICE_RX = re.compile(r"(\d*)\s*[кdк]\s*(\d+)", re.I)


def per_hit(need):
    """Сколько атакующих нужно на одно попадание при нужном броске need (≤1 → 1, выше 20 считаем как 20)."""
    need = max(1, min(20, int(need)))
    return next(p for top, p in TABLE if need <= top)


def avg_damage(dmg):
    """Средний урон строки вида «1к6+2», «2к8 + 3», «7» → число (округление вниз) или None."""
    s = (dmg or "").replace("−", "-").replace(" ", "")
    if not s:
        return None
    total, rest = 0.0, s
    for cnt, sides in DICE_RX.findall(s):
        total += (int(cnt or 1)) * (int(sides) + 1) / 2
    rest = DICE_RX.sub("", s)
    for sign, num in re.findall(r"([+-]?)(\d+)", rest):
        total += -int(num) if sign == "-" else int(num)
    return int(total) if total > 0 else None


def result(ac, bonus, n, dmg="", dtype=""):
    """Итог для Мастера: {"need", "per", "hits", "text", "dmg"}; ac — КД цели, bonus — бонус атаки, n — сколько атакуют."""
    n = max(1, int(n))
    raw = int(ac) - int(bonus)
    need = max(1, min(20, raw))
    per = per_hit(need)
    hits = n // per
    text = f"нужно {need} → по {per} на попадание → {hits} из {n}"
    note = "Выше 20: попадает только «20», считаем как 20." if raw > 20 else ""
    hint = ""
    if hits and dmg:
        kind = f" {dtype}" if dtype else ""
        hint = f"Урон: {hits} × {dmg}{kind}"
    elif not hits:
        hint = "Никто не попадает."
    return {"need": need, "per": per, "hits": hits, "n": n, "text": text, "note": note, "dmg": hint}


def install(a):
    app, get_db = a.app, a.get_db

    def on(cid):
        return bool(a.combat_rules_of(cid).get("mob"))

    def groups(cid):
        """Одинаковые живые враги идущего боя: [{key, name, ids, attacks: [{sel, label, bonus, dmg, dtype}]}] (2 и больше)."""
        db = get_db()
        cb = db.execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if not cb:
            return []
        rows = db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy' ORDER BY id", (cb["id"],)).fetchall()
        out = {}
        for r in rows:
            try:
                ex = json.loads(r["extra"] or "{}") if "extra" in r.keys() else {}
            except (TypeError, ValueError):
                ex = {}
            if (r["hp"] is not None and r["hp"] <= 0) or ex.get("owner") or ex.get("lair") is not None:
                continue
            base = re.sub(r"\s*(?:#?\d+|\(.*\))\s*$", "", r["name"]).strip() or r["name"]
            key = r["monster"] or base
            g = out.setdefault(key, {"key": key, "name": base, "ids": []})
            g["ids"].append(r["id"])
        res = []
        for g in out.values():
            if len(g["ids"]) < 2:
                continue
            g["attacks"] = [{"sel": s["sel"], "bonus": s["bonus"], "dmg": s["dmg"], "dtype": s["dtype"],
                             "label": f"{s['name']} ({'+' if s['bonus'] >= 0 else ''}{s['bonus']}, {s['dmg']} {s['dtype']})".replace(" )", ")")}
                            for s in a.attack_sources(f"en:{g['ids'][0]}", cid) if s["sel"].startswith("src-monster=")]
            if g["attacks"]:
                res.append(g)
        return res

    def targets(cid, entries):
        """Цели с известным КД из строк боя: герои, НПС и враги — [{akey, name, ac}]."""
        out = []
        for e in entries or []:
            if e.get("fallen") or e.get("lair"):
                continue
            cr = a.combat_creature(e["akey"], cid)
            if cr and cr.get("ac"):
                out.append({"akey": e["akey"], "name": cr["name"], "ac": cr["ac"]})
        return out

    def setup(cid, entries):
        """Для шаблона боя: None, если не Мастер или правило выключено."""
        if not (a.is_admin() and on(cid)):
            return None
        gs = groups(cid)
        return {"groups": gs, "targets": targets(cid, entries) if gs else []}

    app.jinja_env.globals["mob_setup"] = setup

    @app.route("/campaign/<int:cid>/mob", methods=["POST"])
    @a.admin_required
    def mob_attack(cid):
        """Посчитать атаку толпы: группа, атака, сколько атакуют, цель → «нужно 14 → по 3 на попадание → 2 из 6»."""
        a.get_campaign(cid)
        if not on(cid):
            return jsonify(ok=False, error="Атаки толпы выключены в настройках кампании."), 400
        g = next((x for x in groups(cid) if x["key"] == request.form.get("group")), None)
        atk = next((x for x in (g or {}).get("attacks") or [] if x["sel"] == request.form.get("attack")), None)
        cr = a.combat_creature(request.form.get("target") or "", cid)
        if not g or not atk or not cr or not cr.get("ac"):
            return jsonify(ok=False, error="Выберите толпу, атаку и цель с известным КД."), 400
        try:
            n = int(request.form.get("n") or len(g["ids"]))
        except ValueError:
            n = len(g["ids"])
        n = max(1, min(n, len(g["ids"])))
        res = result(cr["ac"], atk["bonus"], n, atk["dmg"], atk["dtype"])
        return jsonify(ok=True, target=cr["name"], ac=cr["ac"], bonus=atk["bonus"], **res)
