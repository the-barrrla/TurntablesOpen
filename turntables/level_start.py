"""Герой не того уровня, с которого начинает кампания: загружен из LSS, собран раньше или Мастер сменил уровень.

Ниже стартового — цепочка обычных повышений: у заявки levelups.target стоит уровень, до которого идти. Применили уровень — сразу
открывается следующий, со своими умениями, выборами, хитами и классом. Второго расчёта повышения нет: каждый шаг — app.levelup.
Выше стартового — ничего не меняется само: разницу видят игрок и Мастер (проверка листа), понизить можно одной кнопкой.
То же при загрузке из LSS (turntables/lss_import.py): игрок выбирает ещё до создания героя.

Правило касается героя игрока, пока Мастер его не согласовал: согласованный герой растёт вместе с кампанией. Поднять до стартового
Мастер может любого. Герой, созданный Мастером, согласован сразу — предела у Мастера нет.

Подключение: install(app_module) в app.py. Проверка — tests/test_level_start.py.
"""
import json

from flask import abort, flash, jsonify, redirect, request, url_for

from turntables import dnd_data as D
from turntables import multiclass, passed_levels

LOW, HIGH = "low", "high"
TEXT = {LOW: "Уровень героя ниже стартового: кампания начинается с {}", HIGH: "Уровень героя выше стартового: кампания начинается с {}"}


def upgrade(db):
    if "target" not in {r[1] for r in db.execute("PRAGMA table_info(levelups)")}:
        db.execute("ALTER TABLE levelups ADD COLUMN target INTEGER NOT NULL DEFAULT 0")


def lowered(data, level):
    """Лист того же героя уровнем ниже: у мультикласса уходят последние уровни пути. Лишнее, что выбирают руками, остаётся — его
    назовёт проверка листа; прибавки и черты записанных уровней снимет passed_levels при сохранении."""
    out = json.loads(json.dumps(data))
    path = multiclass.full_path(data)[:level]
    out.update(level=level, hp_max="")
    if multiclass.is_multi(data):
        out.update({"class_path": path, "class": path[0], "subclass": (data.get("subclasses") or {}).get(path[0], "")})
    if level < (D.CLASSES_BY_ID.get(out.get("class")) or {}).get("subclass_level", 1) and len(set(path)) == 1:
        out["subclass"] = ""
    return out


def baked(data, level):
    """Сколько повышений характеристик выше уровня level уже сидит в числах героя без записи, какие они: лист из LSS, старый герой.
    При понижении их не снять — об этом говорят словами."""
    had = passed_levels.settled(data)
    return sum(1 for r in passed_levels.slots(data) if r["hero"] > level and (had.get(r["key"]) or {}).get("m") == passed_levels.OLD)


def baked_text(n):
    return f" Повышения характеристик со снятых уровней ({n}) остались в числах героя: уберите их сами." if n else ""


def install(a):
    app, db = a.app, a.get_db

    def start_of(ch):
        return a.campaign_rules(ch["campaign_id"])["start_level"] if ch.get("campaign_id") else 1

    def gap(ch, any_state=False):
        """{"level", "start", "kind": low | high} — герой не на стартовом уровне; None — на нём или правило его не касается."""
        if not ch.get("campaign_id") or not (ch.get("calc") or {}).get("cls") or not ch.get("owner_id"):
            return None
        if ch.get("approval") == "approved" and not any_state:
            return None
        level, start = ch["calc"]["level"], start_of(ch)
        return None if level == start else {"level": level, "start": start, "kind": LOW if level < start else HIGH}

    def problem(ch):
        """Строка проверки листа или ''. Своего уровня в ней нет: с каждым повышением это тот же вопрос, а не новый."""
        g = gap(ch)
        return TEXT[g["kind"]].format(g["start"]) if g else ""

    def begin(ch, target):
        """Открыть повышения до target: номер заявки, с которой начинать."""
        row = a.pending_levelup(ch["id"])
        if row is not None and row["from_level"] == ch["calc"]["level"]:
            db().execute("UPDATE levelups SET target = ? WHERE id = ?", (target, row["id"]))
            return row["id"]
        db().execute("UPDATE levelups SET status = 'cancelled' WHERE character_id = ? AND status = 'pending'", (ch["id"],))
        return db().execute("INSERT INTO levelups (campaign_id, character_id, from_level, created_at, target) VALUES (?, ?, ?, ?, ?)",
                            (ch["campaign_id"], ch["id"], ch["calc"]["level"], a.now(), target)).lastrowid

    def follow(row, level):
        """Уровень применён: номер следующей заявки цепочки или None — дошли."""
        if not row["target"] or level >= min(row["target"], 20):
            return None
        old = db().execute("SELECT id FROM levelups WHERE character_id = ? AND status = 'pending' AND from_level = ? AND id != ?",
                           (row["character_id"], level, row["id"])).fetchone()
        if old is not None:             # вернулись отменой на уровень назад — дальнейшая заявка уже есть
            db().execute("UPDATE levelups SET target = ? WHERE id = ?", (row["target"], old["id"]))
            return old["id"]
        return db().execute("INSERT INTO levelups (campaign_id, character_id, from_level, created_at, target) VALUES (?, ?, ?, ?, ?)",
                            (row["campaign_id"], row["character_id"], level, a.now(), row["target"])).lastrowid

    def steps(row):
        """Ход цепочки для страниц повышения: {"start", "target", "at", "total", "done": [{"id", "level"}]} или None."""
        if not row["target"]:
            return None
        done, level = [], row["from_level"]
        for r in db().execute("SELECT id, from_level FROM levelups WHERE character_id = ? AND target = ? AND status = 'done' AND id != ?"
                              " ORDER BY id DESC", (row["character_id"], row["target"], row["id"])):
            if r["from_level"] == level - 1:
                level -= 1
                done.insert(0, {"id": r["id"], "level": r["from_level"] + 1})
        return {"start": level, "target": row["target"], "at": row["from_level"] - level + 1, "total": row["target"] - level, "done": done}

    @app.route("/character/<int:cid>/to-start", methods=["POST"])
    @a.login_required
    def hero_to_start(cid):
        """Привести героя к стартовому уровню: up — повышения по одному, down — понизить."""
        ch = a.get_character(cid)
        if not a.can_edit(ch):
            abort(403)
        admin, quiet = a.is_admin(), request.headers.get("X-Requested-With") == "fetch"
        g, act, back = gap(ch, any_state=admin), request.form.get("action", "up"), url_for("character_view", cid=cid)
        # согласованного понижают, только пока идёт нулевая сессия: игра ещё не началась
        if g is None or act != {LOW: "up", HIGH: "down"}[g["kind"]] or act == "down" and gap(ch) is None and a.zero_active(ch["campaign_id"]) is None:
            text = "Герой уже на стартовом уровне или согласован: ничего не изменилось."
            if quiet:
                return jsonify(error=text), 409
            flash(text, "info")
            return redirect(back)
        if act == "up":
            lid = begin(ch, g["start"])
            mine = ch["owner_id"] == a.current_user()["id"]
            a.bump(ch["campaign_id"])
            db().commit()
            if quiet:
                return jsonify(ok=True, lid=lid)
            if mine or request.form.get("go"):
                return redirect(url_for("levelup", lid=lid))
            flash(f"{ch['name']}: повышение до {g['start']} уровня открыто, игрок увидит окно.", "ok")
            return redirect(back)
        data, left = a.clean_character_data(lowered(ch["data"], g["start"])), baked_text(baked(ch["data"], g["start"]))
        blob = json.dumps(data, ensure_ascii=False)
        db().execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?", (blob, a.now(), a.current_user()["id"], cid))
        db().execute("UPDATE levelups SET status = 'cancelled' WHERE character_id = ? AND status = 'pending'", (cid,))
        a.add_character_revision(db(), cid, ch["name"], ch["campaign_id"], ch["owner_id"], blob,
                                 note=f"Уровень {g['level']} → {g['start']}: стартовый уровень кампании." + left)
        st, top = a.load_char_state(cid), D.compute(data)["hp"]
        if st["hp"] is not None and top and st["hp"] > top:
            st["hp"] = top
            a.save_char_state(cid, st)
        a.bump(ch["campaign_id"])
        db().commit()
        if quiet:
            return jsonify(ok=True)
        flash(f"Уровень героя: {g['level']} → {g['start']}. Что теперь лишнее, перечислено в проверке ниже; прежний лист — в истории." + left, "ok")
        return redirect(back)

    a.level_gap, a.level_problem, a.level_begin, a.level_follow, a.level_steps = gap, problem, begin, follow, steps
    app.jinja_env.globals.update(level_gap=gap, level_pending=lambda ch: a.pending_levelup(ch["id"]))
