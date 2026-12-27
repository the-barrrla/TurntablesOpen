"""Поле, фаза 8: скрытое и предметы.

Мастер ставит на поле ловушку, тайник, улику или рычаг (фигура по клеткам в vtt_shapes, слои trap | cache | clue | lever).
Скрытое не уходит никому, кроме Мастера. Когда герой впервые оказывается не дальше 30 футов от скрытого и видит его,
сайт сравнивает пассивное Восприятие героя (в сумраке — с помехой, −5) со Сл: Мастеру — «кто заметил», заметившему
игроку — тайное послание и сам объект на его телефоне. Остальные и телевизор не получают ничего, пока Мастер не нажмёт
«Показать всем». Так же замечаются тайные двери. Ловушка останавливает фишку игрока, вошедшую в её клетки.
Рычаг выполняет связи без программирования: дверь, свет, комната тумана, спрятанные фишки, ловушка.
Тайник (сундук) при открытии кладёт содержимое в общую «Добычу». Засада: Скрытность против пассивного Восприятия.

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import random
import secrets as pysecrets

from flask import abort, g, request

from . import trap_rules as TR
from . import vtt_geom as G

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_noticed (      -- кто из героев что проверил пассивным Восприятием (один раз на героя и объект)
    map_id       INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL,               -- shape (ловушка, тайник, улика, рычаг) | wall (тайная дверь)
    obj_id       INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    ok           INTEGER NOT NULL DEFAULT 0,  -- заметил
    total        INTEGER NOT NULL DEFAULT 0,  -- пассивное Восприятие с поправкой на свет
    created_at   TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (kind, obj_id, character_id)
);
"""
KINDS = {"trap": "Ловушка", "cache": "Тайник", "clue": "Улика", "lever": "Рычаг"}
STATES = {"trap": ("armed", "sprung", "off"), "cache": ("closed", "open"), "lever": ("up", "down"), "clue": ("",)}
STATE_WORD = {"armed": "взведена", "sprung": "сработала", "off": "разряжена", "closed": "закрыт", "open": "открыт", "up": "не нажат", "down": "нажат", "": ""}
NOTICE_FT, MAX_OBJECTS, MAX_CELLS, MAX_LINKS = 30, 200, 60, 12
COIN_KEYS = ("pp", "gp", "ep", "sp", "cp")


def clean_props(kind, f, old):
    """Свойства скрытого объекта из формы поверх прежних."""
    p = dict(old or {"v": 1, "state": STATES[kind][0], "stop": True})

    def text(name, limit):
        if f.get(name) is not None:
            p[name] = " ".join(f.get(name).split())[:limit] if name == "name" else f.get(name).strip()[:limit]

    def num(name, lo, hi):
        if f.get(name) is not None:
            v = f.get(name, type=int)
            p[name] = max(lo, min(hi, v)) if v is not None else 0
    text("name", 75)
    text("text", 750)
    num("dc", 0, 40)
    if f.get("find") in TR.FIND:
        p["find"] = f.get("find")
    if kind == "trap":
        text("effect", 360)
        text("note", 1450)
        num("dc_disarm", 0, 40)
        if f.get("stop") is not None:
            p["stop"] = f.get("stop") == "1"
    if kind == "cache":
        num("dc_pick", 0, 40)
        if f.get("locked") is not None:
            p["locked"] = f.get("locked") == "1"
        if any(f.get("c_" + k) is not None for k in COIN_KEYS):
            p["coins"] = {k: max(0, min(10 ** 7, f.get("c_" + k, type=int) or 0)) for k in COIN_KEYS}
        if f.get("items") is not None:
            items = []
            for line in f.get("items").splitlines()[:30]:
                line = " ".join(line.split())
                if not line:
                    continue
                name, _, qty = line.rpartition("×") if "×" in line else (line, "", "")
                if not name:
                    name, qty = line, ""
                items.append([name.strip()[:100], max(1, min(9999, int(qty))) if qty.strip().isdigit() else 1])
            p["items"] = items
    if f.get("state") in STATES[kind]:
        p["state"] = f.get("state")
    if not p.get("name"):
        p["name"] = KINDS[kind]
    return p


def install(a, K):
    app, get_db, now, jload = a.app, a.get_db, a.now, K.jload

    def objs(mid):
        cache = g.setdefault("_vtt_secret", {})
        if mid not in cache:
            cache[mid] = [dict(r) for r in get_db().execute(
                "SELECT * FROM vtt_shapes WHERE map_id = ? AND layer IN ('trap', 'cache', 'clue', 'lever') ORDER BY id", (mid,))]
        return cache[mid]

    def forget(mid):
        (g.get("_vtt_secret") or {}).pop(mid, None)

    def cells_of(o):
        return [tuple(c) for c in jload(o["geom"]).get("cells", [])]

    def centers(m, o):
        gd = K.gdict(m)
        return [G.cell_center(gd, c) for c in cells_of(o)]

    def skey(sid):
        r = get_db().execute("SELECT * FROM vtt_shapes WHERE id = ?", (sid,)).fetchone()
        return {f"s{sid}": dict(r) if r else None}

    def heroes(m, info):
        """Герои на поле, которые могут замечать: [(фишка, id героя, имя, владелец)] — без павших и лежащих без сознания."""
        out = []
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? AND actor LIKE 'pc:%' ORDER BY id", (m["id"],)):
            i = info.get(t["actor"]) or {}
            live = i.get("live") or {}
            conds = {x["k"] for x in live.get("conds") or []}
            if not i or live.get("dead") or live.get("down") or "unconscious" in conds or "blinded" in conds:
                continue
            out.append((t, int(t["actor"][3:]), i.get("name", ""), i.get("owner")))
        return out

    def sees(m, t, x, y, skip=None):
        """Как герой видит точку: 0 — не видит, 128 — в сумраке, 255 — ясно. Без тумана «по зрению» — по прямой без стен
        (skip — сама тайная дверь, на которую смотрят: она себя не заслоняет)."""
        if K.fog_mode(m) in ("vision", "both"):
            return K.vision_level(m, f"h{t['id']}", x, y)
        for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ?", (m["id"],)):
            if w["id"] != skip and w["flags"] & 2 and not (w["kind"] in ("door", "secret") and w["door"] in ("open", "broken")):
                if G.seg_hit(t["x"], t["y"], x, y, w["x1"], w["y1"], w["x2"], w["y2"]):
                    return 0
        return 255

    def passive_of(cid, chid, find="per"):
        cache = g.setdefault("_vtt_passive", {})
        if chid not in cache:
            chars = a.load_characters("c.id = ? AND c.campaign_id = ?", (chid, cid), everyone=True)      # расчёт: число наружу не идёт
            cache[chid] = {k: TR.passive(chars[0]["calc"] if chars else {}, k) for k in TR.FIND}
        return cache[chid].get(find, cache[chid]["per"])

    def whisper(cid, uid, body):
        """Тайное послание игроку — существующим механизмом сайта."""
        if not uid or not body:
            return
        db = get_db()
        mid = db.execute("INSERT INTO gm_messages (campaign_id, batch, body, style, sign, vanish, typewriter, sound, created_at) VALUES (?, ?, ?, 'whisper', '', 0, 0, 1, ?)",
                         (cid, pysecrets.token_hex(4), body[:5000], now())).lastrowid
        db.execute("INSERT INTO gm_message_to (message_id, user_id) VALUES (?, ?)", (mid, uid))

    def targets(m):
        """Всё скрытое, что можно заметить: [(вид записи, id, название, Сл, текст, точки, чем — Восприятие или Анализ)]."""
        out = []
        for o in objs(m["id"]):
            p = jload(o["props"])
            if o["vis"] == "gm" and p.get("dc"):
                out.append(("shape", o["id"], p.get("name") or KINDS[o["layer"]], p["dc"], p.get("text", ""), centers(m, o), p.get("find", "per")))
        for w in get_db().execute("SELECT * FROM vtt_walls WHERE map_id = ? AND kind = 'secret' AND dc_find > 0", (m["id"],)):
            out.append(("wall", w["id"], "Тайная дверь", w["dc_find"], "Вы замечаете тайную дверь.", [((w["x1"] + w["x2"]) / 2, (w["y1"] + w["y2"]) / 2)], "per"))
        return out

    def check(m, c, only=None, anywhere=False):
        """Проверка «кто заметил». only — (вид, id): только этот объект; anywhere — без условия «в 30 фт. и в поле зрения»
        («Проверить сейчас»). Возвращает число новых проверок."""
        tg = [x for x in targets(m) if only is None or (x[0], x[1]) == only]
        if not tg:
            return 0
        db, cid = get_db(), m["campaign_id"]
        info = K.actors(cid, "gm")["info"]
        hs = heroes(m, info)
        if not hs:
            return 0
        have = {(r["kind"], r["obj_id"], r["character_id"]) for r in db.execute("SELECT kind, obj_id, character_id FROM vtt_noticed WHERE map_id = ?", (m["id"],))}
        per_ft = (m["grid_ft"] or 5) / (m["grid_px"] or 70.0)
        made = 0
        for kind, oid, name, dc, text, pts, find in tg:
            res = []
            for t, chid, hname, owner in hs:
                if (kind, oid, chid) in have:
                    continue
                best = 0
                for x, y in pts:
                    near = anywhere or ((x - t["x"]) ** 2 + (y - t["y"]) ** 2) ** .5 * per_ft <= NOTICE_FT + .5
                    if near:
                        best = max(best, 255 if anywhere and K.fog_mode(m) not in ("vision", "both") else sees(m, t, x, y, oid if kind == "wall" else None))
                if not best:
                    continue                      # ещё не подошёл или не видит: проверка впереди
                dim = best < 255 and find != "inv"          # сумрак мешает смотреть, а не соображать
                total = passive_of(cid, chid, find) - (5 if dim else 0)
                ok = total >= dc
                db.execute("INSERT OR REPLACE INTO vtt_noticed (map_id, kind, obj_id, character_id, ok, total, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (m["id"], kind, oid, chid, int(ok), total, now()))
                res.append((hname, total, ok, owner, dim))
                made += 1
            if not res:
                continue
            yes = [f"{n} ({v} ≥ {dc}{', в сумраке −5' if dim else ''})" for n, v, ok, _, dim in res if ok]
            no = [f"{n} ({v}{', в сумраке −5' if dim else ''})" for n, v, ok, _, dim in res if not ok]
            K.write_op(m, "note", [], label=f"⚠ {name} ({'Анализ ' if find == 'inv' else ''}Сл {dc}): " + "; ".join(x for x in ("заметили — " + ", ".join(yes) if yes else "", "не заметили — " + ", ".join(no) if no else "") if x))
            for n, v, ok, owner, dim in res:
                if ok:
                    whisper(cid, owner, f"{n} замечает: {text}" if text else f"{n} замечает что-то необычное: {name.lower()}.")
        if made:
            a.bump(cid)
        return made

    def scan(m, c=None):
        """Вызывается при запросе состояния поля: новые проверки «кто заметил». Возвращает свежую строку поля."""
        if not targets(m):
            return m
        if c is None:
            c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        if not check(m, c):
            return m
        get_db().commit()
        return get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.secret_scan = scan

    def noticed_by(m, uid):
        """Что заметили герои этого игрока: {(вид, id)}."""
        q = get_db().execute("SELECT n.kind, n.obj_id FROM vtt_noticed n JOIN characters ch ON ch.id = n.character_id"
                             " WHERE n.map_id = ? AND n.ok = 1 AND ch.owner_id = ?", (m["id"], uid))
        return {(r["kind"], r["obj_id"]) for r in q}

    K.noticed_by = noticed_by

    def view(out, m, role, uid):
        """Скрытое в состоянии поля: Мастеру — всё и «кто заметил»; игроку — показанное всем и замеченное его героями;
        телевизору — только показанное всем. Под туманом показанное не уходит."""
        mine = noticed_by(m, uid) if role == "pl" else set()
        rows, db = [], get_db()
        seen = {}
        if role == "gm":
            for r in db.execute("SELECT n.kind, n.obj_id, n.ok, n.total, ch.name FROM vtt_noticed n JOIN characters ch ON ch.id = n.character_id WHERE n.map_id = ?", (m["id"],)):
                seen.setdefault((r["kind"], r["obj_id"]), []).append({"n": r["name"], "ok": bool(r["ok"]), "v": r["total"]})
        gd = K.gdict(m)
        for o in objs(m["id"]):
            p = jload(o["props"])
            cells = cells_of(o)
            if role != "gm":
                noticed = ("shape", o["id"]) in mine
                if not (o["vis"] == "all" or noticed):
                    continue
                if not noticed and all(K.fog_closed_at(m, *G.cell_center(gd, cc)) for cc in cells):
                    continue
                d = {"id": o["id"], "k": o["layer"], "cells": [list(x) for x in cells], "name": p.get("name", ""), "state": p.get("state", ""), "text": p.get("text", "") if noticed else ""}
                if noticed and o["vis"] != "all":
                    d["mine"] = True              # видит только этот игрок: мягкая обводка
                rows.append(d)
                continue
            d = {"id": o["id"], "k": o["layer"], "cells": [list(x) for x in cells], "vis": o["vis"], "seen": seen.get(("shape", o["id"]), [])}
            d.update({k: p.get(k) for k in ("name", "dc", "find", "text", "state", "effect", "note", "dc_disarm", "stop", "locked", "dc_pick", "coins", "items", "links") if p.get(k) is not None})
            rows.append(d)
        out["secrets"] = rows
        if role == "gm":
            out["wseen"] = {str(k[1]): v for k, v in seen.items() if k[0] == "wall"}
        elif role == "pl":
            ids = [k[1] for k in mine if k[0] == "wall"]
            if ids:                               # тайные двери, которые заметил герой игрока: значок двери только у него
                have = {d["id"] for d in out.get("doors", [])}
                for w in db.execute(f"SELECT * FROM vtt_walls WHERE map_id = ? AND kind = 'secret' AND id IN ({','.join('?' * len(ids))})", (m["id"], *ids)):
                    if w["id"] not in have:
                        out.setdefault("doors", []).append({"id": w["id"], "s": [round(w[k], 2) for k in ("x1", "y1", "x2", "y2")], "open": w["door"] in ("open", "broken"), "mine": True})

    base_extras = K.play_extras

    def extras(out, m, c, role, uid, args, full):
        base_extras(out, m, c, role, uid, args, full)
        if role != "gm" and "doors" not in out:
            K.wall_view(out, m, role)             # двери — в каждом ответе: замеченная тайная дверь должна появиться сразу
        view(out, m, role, uid)

    K.play_extras = extras

    # ---------------- ловушка на пути ----------------
    def trap_on_path(m, cells):
        """Первая клетка пути, попавшая в взведённую ловушку: (номер клетки, строка ловушки) или None."""
        traps = []
        for o in objs(m["id"]):
            if o["layer"] == "trap" and jload(o["props"]).get("state", "armed") == "armed":
                traps.append((set(cells_of(o)), o))
        if not traps:
            return None
        for i in range(1, len(cells)):
            for zone, o in traps:
                if tuple(cells[i]) in zone:
                    return i, o
        return None

    def spring(m, o, who):
        """Ловушка сработала: становится видна всем. Возвращает (до, после, текст для Мастера)."""
        p = jload(o["props"])
        p["state"] = "sprung"
        before = {f"s{o['id']}": dict(o)}
        get_db().execute("UPDATE vtt_shapes SET props = ?, vis = 'all', updated_at = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), now(), o["id"]))
        forget(m["id"])
        return before, skey(o["id"]), f"ловушка «{p.get('name') or 'Ловушка'}» сработала: {who}" + (f" — {p['effect']}" if p.get("effect") else "")

    K.trap_on_path, K.trap_spring = trap_on_path, spring

    # ---------------- кто рядом ----------------
    def near_token(m, c, o, uid, info):
        """Фишка игрока рядом с объектом (не дальше 5 фт. от одной из его клеток) или None."""
        px, best = m["grid_px"] or 70.0, None
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (m["id"],)):
            i = info.get(t["actor"]) or {}
            if not ((t["actor"].startswith("pc:") and i.get("owner") == uid) or uid in (jload(t["data"]).get("controllers") or [])):
                continue
            d = min(max(abs(x - t["x"]), abs(y - t["y"])) for x, y in centers(m, o)) - (G.SIZES.get(t["size"], 1) - 1) * px / 2
            if best is None or d < best[1]:
                best = (dict(t), d)
        return best

    def player_gate(m, c, o, uid):
        """Может ли игрок потрогать объект: виден ему, фишка рядом, сейчас можно действовать. → (фишка, имя) или ответ-отказ."""
        if not (o["vis"] == "all" or ("shape", o["id"]) in noticed_by(m, uid)):
            return None, K.fail("Объект не найден.", 409, "gone")
        if not K.vtt_rules(c).get("doors_players", True):
            return None, K.fail("Двери, рычаги и сундуки трогает Мастер. Скажите ему.", 403, "gm_only")
        info, ctx = K.actors(m["campaign_id"], "pl")["info"], K.play_context(m)
        mine = near_token(m, c, o, uid, info)
        if mine is None:
            return None, K.fail("Вашей фишки нет на этом поле.", 403, "foreign")
        t, dist = mine
        why = K.cannot_move(t, m, c, ctx, info, uid)
        if why:
            return None, K.fail(why[1], 403, why[0])
        if dist > (m["grid_px"] or 70.0) * 1.05:
            return None, K.fail("Подойдите ближе: не дальше 5 футов.", 409, "far")
        return (t, (info.get(t["actor"]) or {}).get("name") or K.token_name(t)), None

    # ---------------- рычаг: связи ----------------
    def run_links(m, links):
        """Выполняет связи рычага. Возвращает (до, после, номера фишек, список слов для журнала, открыт ли туман)."""
        db, mid = get_db(), m["id"]
        before, after, tids, words, fog = {}, {}, [], [], False
        for ln in links:
            t, do = ln.get("t"), ln.get("do", "toggle")
            if t == "door":
                w = db.execute("SELECT * FROM vtt_walls WHERE id = ? AND map_id = ? AND kind IN ('door', 'secret')", (ln.get("id"), mid)).fetchone()
                if w is None or w["door"] == "broken":
                    continue
                new = "open" if do == "open" else "closed" if do == "close" else ("closed" if w["door"] == "open" else "open")
                before[f"w{w['id']}"] = dict(w)
                db.execute("UPDATE vtt_walls SET door = ? WHERE id = ?", (new, w["id"]))
                after[f"w{w['id']}"] = dict(db.execute("SELECT * FROM vtt_walls WHERE id = ?", (w["id"],)).fetchone())
                words.append("дверь открыта" if new == "open" else "дверь закрыта")
            elif t == "light":
                r = db.execute("SELECT * FROM vtt_lights WHERE id = ? AND map_id = ?", (ln.get("id"), mid)).fetchone()
                if r is None:
                    continue
                new = 1 if do == "on" else 0 if do == "off" else (0 if r["lit"] else 1)
                before[f"l{r['id']}"] = dict(r)
                db.execute("UPDATE vtt_lights SET lit = ? WHERE id = ?", (new, r["id"]))
                after[f"l{r['id']}"] = dict(db.execute("SELECT * FROM vtt_lights WHERE id = ?", (r["id"],)).fetchone())
                words.append("свет зажжён" if new else "свет погашен")
            elif t == "room":
                r = db.execute("SELECT * FROM vtt_shapes WHERE id = ? AND map_id = ? AND layer = 'room'", (ln.get("id"), mid)).fetchone()
                if r is None or K.fog_mode(m) not in ("manual", "both"):
                    continue
                fid = db.execute("INSERT INTO vtt_fog_ops (map_id, op, shape, draft, user_id, created_at) VALUES (?, 'show', ?, 0, ?, ?)",
                                 (mid, r["geom"], a.current_user()["id"], now())).lastrowid
                before[f"f{fid}"] = None
                after[f"f{fid}"] = dict(db.execute("SELECT * FROM vtt_fog_ops WHERE id = ?", (fid,)).fetchone())
                words.append(f"открыта комната «{jload(r['props']).get('name', '')}»")
                fog = True
            elif t == "tokens":
                rows = K.token_rows(mid, [int(i) for i in ln.get("ids") or []][:60])
                rows = {i: r for i, r in rows.items() if r["hidden"]}
                if not rows:
                    continue
                before.update(rows)
                db.execute(f"UPDATE vtt_tokens SET hidden = 0 WHERE id IN ({','.join('?' * len(rows))})", list(rows))
                after.update(K.token_rows(mid, list(rows)))
                tids += list(rows)
                words.append(f"показаны фишки: {len(rows)}")
            elif t == "trap":
                r = db.execute("SELECT * FROM vtt_shapes WHERE id = ? AND map_id = ? AND layer = 'trap'", (ln.get("id"), mid)).fetchone()
                if r is None:
                    continue
                p = jload(r["props"])
                p["state"] = "off" if do != "arm" else "armed"
                before[f"s{r['id']}"] = dict(r)
                db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"]))
                after.update(skey(r["id"]))
                words.append("ловушка разряжена" if p["state"] == "off" else "ловушка взведена")
        return before, after, tids, words, fog

    def link_text(m, ln):
        db, t = get_db(), ln.get("t")
        if t == "door":
            return {"open": "открыть дверь", "close": "закрыть дверь"}.get(ln.get("do"), "дверь: открыть / закрыть")
        if t == "light":
            r = db.execute("SELECT name FROM vtt_lights WHERE id = ?", (ln.get("id"),)).fetchone()
            return f"свет «{r['name'] if r else '?'}»: зажечь / погасить"
        if t == "room":
            r = db.execute("SELECT props FROM vtt_shapes WHERE id = ?", (ln.get("id"),)).fetchone()
            return f"открыть комнату тумана «{jload(r['props']).get('name', '') if r else '?'}»"
        if t == "tokens":
            return f"показать спрятанные фишки: {len(ln.get('ids') or [])}"
        if t == "trap":
            return "разрядить ловушку"
        return "?"

    # ---------------- сундук → «Добыча» ----------------
    def open_cache(m, c, o, who, by="gm"):
        """Открывает тайник: содержимое уходит в общую добычу кампании (с отменой через лог), тайник виден всем."""
        db, cid = get_db(), m["campaign_id"]
        p = jload(o["props"])
        snap, got = a.Snapshot(), []
        rows = [(name, "other", qty, 0, {}) for name, qty in p.get("items") or []]
        for name, _kind, qty, _weight, _data in rows:
            lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, 'other', ?, 0, '{}', ?)", (cid, name, qty, now())).lastrowid
            snap._add(f"row:loot:{lid}", None)
            got.append(f"«{name}»" + (f" ×{qty}" if qty > 1 else ""))
        coins = {k: v for k, v in (p.get("coins") or {}).items() if v}
        if coins:
            snap._add(f"lootc:{cid}", a.loot_raw(cid))
            have = a.loot_coins(cid)
            a.save_loot_coins(cid, {k: have.get(k, 0) + coins.get(k, 0) for k in COIN_KEYS})
            got.append(a.coins_text(coins))
        before = {f"s{o['id']}": dict(o)}
        p.update(state="open", locked=False, items=[], coins={})
        db.execute("UPDATE vtt_shapes SET props = ?, vis = 'all', updated_at = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), now(), o["id"]))
        forget(m["id"])
        name = p.get("name") or "Тайник"
        if got:
            a.log_event(cid, f"{who} открывает «{name}». В общую добычу: " + ", ".join(got), kind="item", undo=snap.dump())
            # карты раскрывает тот, кто открыл тайник: by — "gm" или "pc:номер героя" (turntables/loot_cards.py)
            if not a.loot_cards_scene(cid, rows, ", ".join(got), coins, {"cards_by": by}):
                a.fx_event(cid, "loot", sub=", ".join(got), **a.loot_card_one(rows, coins))
        a.bump(cid)
        return before, skey(o["id"]), f"{who} открывает «{name}»" + (": в добычу " + ", ".join(got) if got else ": пусто")

    def stealth_of(t):
        """Бонус Скрытности существа за фишкой: навык из статблока, иначе модификатор Ловкости."""
        mon = a.bestiary.get(t["monster"], get_db()) if t["monster"] else None
        if not mon:
            return 0
        for name, bonus in mon.get("skills") or []:
            if "скрытн" in str(name).lower():
                return int(bonus)
        ab = mon.get("ab")
        dex = ab.get("dex") if isinstance(ab, dict) else ab[1] if isinstance(ab, (list, tuple)) and len(ab) > 1 else 10
        try:
            return (int(dex) - 10) // 2
        except (TypeError, ValueError):
            return 0

    # ---------------- маршрут ----------------
    @app.route("/map/<int:mid>/secret", methods=["POST"])
    @a.login_required
    def vtt_secret(mid):
        m, c, role = K.get_field(mid)
        db, f, uid = get_db(), request.form, a.current_user()["id"]
        act, since = f.get("action", ""), f.get("since", type=int)
        if role == "tv" or (role != "gm" and act not in ("pull", "open")):
            abort(403)
        if act == "ambush":                   # засада: Скрытность каждого против пассивного Восприятия героев
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:60]
            except (ValueError, TypeError):
                ids = []
            toks = [t for t in K.token_rows(mid, ids).values() if not t["actor"].startswith("pc:")]
            info = K.actors(m["campaign_id"], "gm")["info"]
            hs = heroes(m, info)
            if not toks or not hs:
                return K.fail("Выделите фишки засады; на поле должны быть герои.", 409, "empty")
            fixed = f.get("stealth", type=int)
            rolls = []
            for t in toks:
                d = random.randint(1, 20)
                rolls.append({"name": K.token_name(t), "total": fixed if fixed is not None else d + stealth_of(t), "d": None if fixed is not None else d})
            caught, alert = [], []
            for t, chid, hname, owner in hs:
                pp = passive_of(m["campaign_id"], chid)
                hidden_ok = sum(1 for r in rolls if r["total"] > pp)          # ничья — в пользу того, кто замечает
                (caught if hidden_ok * 2 >= len(rolls) else alert).append(f"{hname} (пасс. {pp})")
            label = "Засада — Скрытность: " + ", ".join(f"{r['name']} {r['total']}" for r in rolls) + ". " + \
                    ("Застигнуты врасплох: " + ", ".join(caught) + ". " if caught else "") + ("Заметили: " + ", ".join(alert) + "." if alert else "")
            K.write_op(m, "note", [], label=label)
            return K.done(m, c, since, report={"rolls": rolls, "surprised": caught, "noticed": alert, "text": label})
        if act == "add":
            kind = f.get("kind")
            if kind not in KINDS:
                return K.fail("Неизвестный вид объекта.")
            try:
                cells = sorted({(int(p[0]), int(p[1])) for p in json.loads(f.get("cells") or "[]") if abs(int(p[0])) < 5000 and abs(int(p[1])) < 5000})[:MAX_CELLS]
            except (ValueError, TypeError, IndexError):
                cells = []
            if not cells:
                return K.fail("Отметьте клетки объекта.")
            if len(objs(mid)) >= MAX_OBJECTS:
                return K.fail("На поле слишком много скрытых объектов.", 409, "many")
            props = clean_props(kind, f, None)
            vis = "all" if f.get("vis") == "all" else "gm"
            sid = db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, ?, 'cells', ?, ?, ?, ?, ?)",
                             (mid, kind, json.dumps({"v": 1, "cells": cells}), json.dumps(props, ensure_ascii=False), vis, now(), now())).lastrowid
            forget(mid)
            K.write_op(m, "edit", [], {f"s{sid}": None}, skey(sid), f"{KINDS[kind]} «{props['name']}» поставлена" if kind in ("trap", "clue") else f"{KINDS[kind]} «{props['name']}» поставлен")
            return K.done(m, c, since, id=sid)
        o = next((x for x in objs(mid) if x["id"] == f.get("id", type=int)), None)
        if o is None:
            return K.fail("Объект не найден. Возможно, его уже убрали.", 409, "gone")
        kind, p = o["layer"], jload(o["props"])
        name = p.get("name") or KINDS[kind]
        before = {f"s{o['id']}": dict(o)}
        if act in ("pull", "open"):
            who, by = "Мастер", "gm"
            if role != "gm":
                got, refuse = player_gate(m, c, o, uid)
                if refuse:
                    return refuse
                who, by = got[1], got[0]["actor"]
            if act == "pull" and kind == "lever":
                b2, a2, tids, words, fog = run_links(m, p.get("links") or [])
                p["state"] = "down" if p.get("state") != "down" else "up"
                db.execute("UPDATE vtt_shapes SET props = ?, updated_at = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), now(), o["id"]))
                forget(mid)
                before.update(b2)
                after = dict(a2, **skey(o["id"]))
                K.write_op(m, "edit", tids, before, after, f"{who}: рычаг «{name}»" + (" (" + ", ".join(words) + ")" if words else ", ничего не произошло"))
                if fog or tids:
                    K.fog_bump(m, True)
                    a.bump(m["campaign_id"])
                return K.done(m, c, since, words=words)
            if act == "open" and kind == "cache":
                if p.get("state") == "open":
                    return K.fail("Уже открыто.", 409, "state")
                if p.get("locked") and role != "gm":
                    K.write_op(m, "note", [], label=f"⚠ {who} пробует открыть «{name}» — заперто" + (f" (Сл взлома {p['dc_pick']})" if p.get("dc_pick") else ""))
                    return K.done(m, c, since, locked=True)
                b2, a2, label = open_cache(m, c, o, who, by)
                K.write_op(m, "edit", [], b2, a2, label)
                return K.done(m, c, since, opened=True)
            return K.fail("Этот объект так не работает.", 409, "state")
        if act == "edit":
            p = clean_props(kind, f, p)
            sets, args = ["props = ?", "updated_at = ?"], [json.dumps(p, ensure_ascii=False), now()]
            if f.get("vis") in ("all", "gm"):
                sets.append("vis = ?")
                args.append(f.get("vis"))
            if f.get("cells") is not None:
                try:
                    cells = sorted({(int(q[0]), int(q[1])) for q in json.loads(f.get("cells"))})[:MAX_CELLS]
                except (ValueError, TypeError, IndexError):
                    cells = []
                if cells:
                    sets.append("geom = ?")
                    args.append(json.dumps({"v": 1, "cells": cells}))
            db.execute(f"UPDATE vtt_shapes SET {', '.join(sets)} WHERE id = ?", (*args, o["id"]))
            label = f"«{p['name']}»: " + ("показано всем" if f.get("vis") == "all" else "скрыто" if f.get("vis") == "gm" else STATE_WORD.get(f.get("state"), "") or "изменено")
        elif act == "del":
            db.execute("DELETE FROM vtt_shapes WHERE id = ?", (o["id"],))
            db.execute("DELETE FROM vtt_noticed WHERE kind = 'shape' AND obj_id = ?", (o["id"],))
            forget(mid)
            K.write_op(m, "edit", [], before, {f"s{o['id']}": None}, f"«{name}» убрано")
            return K.done(m, c, since)
        elif act == "check":                  # «Проверить сейчас»: все герои на поле, без условия расстояния
            forget(mid)
            n = check(m, c, only=("shape", o["id"]), anywhere=True)
            if not n:
                return K.fail("Проверять некого: все герои на поле уже проверены (или у объекта нет Сл, или он показан всем).", 409, "empty")
            return K.done(m, c, since, checked=n)
        elif act == "forget":
            db.execute("DELETE FROM vtt_noticed WHERE kind = 'shape' AND obj_id = ?", (o["id"],))
            K.write_op(m, "note", [], label=f"«{name}»: забыто, кто заметил")
            a.bump(m["campaign_id"])
            return K.done(m, c, since)
        elif act == "link_add":
            links = list(p.get("links") or [])
            t = f.get("t")
            if kind != "lever" or t not in ("door", "light", "room", "tokens", "trap") or len(links) >= MAX_LINKS:
                return K.fail("Такую связь добавить нельзя.")
            ln = {"t": t, "do": f.get("do") if f.get("do") in ("open", "close", "toggle", "on", "off", "arm") else "toggle"}
            if t == "tokens":
                try:
                    ln["ids"] = [int(i) for i in json.loads(f.get("ids") or "[]")][:60]
                except (ValueError, TypeError):
                    ln["ids"] = []
                if not ln["ids"]:
                    return K.fail("Выделите фишки, которые рычаг должен показать.")
            else:
                ln["id"] = f.get("target", type=int) or 0
                table, cond = {"door": ("vtt_walls", "kind IN ('door', 'secret')"), "light": ("vtt_lights", "1 = 1"), "room": ("vtt_shapes", "layer = 'room'"), "trap": ("vtt_shapes", "layer = 'trap'")}[t]
                if not db.execute(f"SELECT 1 FROM {table} WHERE id = ? AND map_id = ? AND {cond}", (ln["id"], mid)).fetchone():
                    return K.fail("Не нашлось, с чем связать рычаг.", 409, "gone")
            ln["text"] = link_text(m, ln)
            links.append(ln)
            p["links"] = links
            db.execute("UPDATE vtt_shapes SET props = ?, updated_at = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), now(), o["id"]))
            label = f"Рычаг «{name}» связан: {ln['text']}"
        elif act == "link_del":
            links = list(p.get("links") or [])
            i = f.get("i", type=int)
            if i is None or not (0 <= i < len(links)):
                return K.fail("Связь не найдена.", 409, "gone")
            links.pop(i)
            p["links"] = links
            db.execute("UPDATE vtt_shapes SET props = ?, updated_at = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), now(), o["id"]))
            label = f"Рычаг «{name}»: связь убрана"
        else:
            return K.fail("Неизвестное действие.")
        forget(mid)
        K.write_op(m, "edit", [], before, skey(o["id"]), label)
        return K.done(m, c, since)

    def copy_secrets(src_mid, dst_mid):
        for o in objs(src_mid):
            p = jload(o["props"])
            p.pop("links", None)              # связи указывают на объекты исходного поля
            get_db().execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, ?, 'cells', ?, ?, ?, ?, ?)",
                             (dst_mid, o["layer"], o["geom"], json.dumps(p, ensure_ascii=False), o["vis"], now(), now()))

    K.copy_secrets = copy_secrets
