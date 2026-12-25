"""Сцены за столом, которым нужны данные сайта (static/fx-table.js): бой, короткий отдых, путь по карте.

«Бой!» висит, пока все не впишут инициативу: страница узнаёт из опроса, кто уже вписал (ini_wait), а когда
вписал последний — получает событие initiative и показывает порядок ходов. Короткий отдых ждёт так же: rest —
кто ещё тратит кости хитов, событие rest-done — итог привала. Итоги боя и путь приходят одним событием.

Что кому видно: спрятанных участников и неоткрытых НПС игроки и телевизор не получают (combat_state уже
отфильтрован); урон отряда по врагам — только Мастеру, если в кампании хиты врагов скрыты (ключ gm события).

Подключение: install(app_module) в конце app.py; /live и /tv/state зовут функции отсюда.
"""
import json

from flask import url_for

from . import world_calendar as wcal

MAX_DAYS = 6          # подписей дней в сцене пути


def trip_days(start, minutes, days, cfg):
    """Даты дней пути по календарю мира: не больше MAX_DAYS, первый и последний — всегда."""
    if start is None or days < 1:
        return []
    marks = [start + k * wcal.DAY for k in range(days - 1)] + [start + minutes]
    if len(marks) > MAX_DAYS:
        step = (len(marks) - 1) / (MAX_DAYS - 1)
        marks = [marks[round(i * step)] for i in range(MAX_DAYS)]
    out = []
    for t in marks:
        text = wcal.date_text(t, cfg, year=False)
        if not out or out[-1] != text:
            out.append(text)
    return out


def install(a):
    get_db = a.get_db

    def photo(name):
        return url_for("portrait_file", name=name) if name else ""

    # ---------------- инициатива ----------------
    def seen_entries(cs, tv=False):
        return a.band_faces([e for e in cs["entries"] if not (tv and e.get("hidden"))])      # Мастер в предпросмотре ТВ видит то же, что телевизор

    def ini_rows(cs, tv=False):
        return [{"id": e["id"], "name": e["name"], "kind": e["kind"], "ini": e["initiative"], "av": photo(e["portrait"])} for e in seen_entries(cs, tv)]

    def ini_order(cs, tv=False):
        return [{"name": e["name"], "kind": e["kind"], "init": e["initiative"], "av": photo(e["portrait"])}
                for e in seen_entries(cs, tv) if e["initiative"] is not None and not e.get("fallen")]

    def first_turn(cb):
        return cb["round"] == 1 and cb["turn"] == 0

    def ini_wait(cs, tv=False):
        """Бой ещё не начался: кого ждём. None — ждать некого или ходы уже пошли."""
        if not cs or not first_turn(cs["row"]) or not any(r["initiative"] is None for r in cs["entries"]):
            return None
        return {"key": f"cb-{cs['row']['id']}", "rows": ini_rows(cs, tv)}

    def combat_start(cs, tv=False):
        """Данные сцены «Бой!»: кого ждём, а если уже вписали все — сразу порядок ходов."""
        d = {"key": f"cb-{cs['row']['id']}", "rows": ini_rows(cs, tv)}
        if not any(e["initiative"] is None for e in cs["entries"]):
            d["order"] = ini_order(cs, tv)
        return d

    def no_ini(cb_id):
        return get_db().execute("SELECT COUNT(*) FROM combatants WHERE combat_id = ? AND initiative IS NULL", (cb_id,)).fetchone()[0]

    def ini_done(cid, cb, before):
        """После записи инициативы: вписал последний — всем порядок ходов. before — скольких ждали до записи."""
        if before and first_turn(cb) and not no_ini(cb["id"]):
            a.fx_event(cid, "initiative", cb=cb["id"])

    a.ini_missing, a.ini_done, a.ini_wait, a.combat_start_data = no_ini, ini_done, ini_wait, combat_start

    # ---------------- событие для зрителя ----------------
    def fx_rows(rows, admin, combats, tv=False, uid=None):
        """События → то, что получит зритель. combats: {кампания: combat_state} — порядок ходов у каждого свой
        (без спрятанных); ключ gm — только Мастеру. uid — игрок: в дележе (loot-distributed) получает mine — номера своих
        героев, и сцена показывает ему его долю; Мастер и телевизор видят общую ведомость. В итоге привала (rest-done) так же:
        что вернулось, кроме хитов, — только у своих героев. Владельцы (o) не уходят никому."""
        out = []
        for r in rows:
            data, key = json.loads(r["data"] or "{}"), f"fx-{r['id']}"
            extra = data.pop("gm", None)
            if admin and extra:
                data.update(extra)
            if r["kind"] == "loot-distributed":
                owners = [h.pop("o", None) for h in data.get("heroes") or []]
                mine = [i for i, o in enumerate(owners) if uid and o == uid] if not admin and not tv else []
                if mine:
                    data["mine"] = mine
            if r["kind"] == "rest-done":              # чужие ячейки и умения — не наше дело: у остальных только хиты и кости
                for h in data.get("heroes") or []:
                    o, back = h.pop("o", None), h.pop("back", None)
                    if uid and o == uid and not admin and not tv:
                        h["mine"], h["back"] = 1, back or []
            if r["kind"] == "initiative":
                cs = combats.get(r["campaign_id"])
                if not cs or cs["row"]["id"] != data.get("cb"):
                    continue                  # бой уже кончился
                data, key = {"order": ini_order(cs, tv)}, f"cb-{data['cb']}-order"
                if not data["order"]:
                    continue
            out.append({"key": key, "kind": r["kind"], "data": data})
        return out

    a.fx_rows = fx_rows

    # ---------------- итоги боя ----------------
    def combat_end(cid, cb):
        """Плашки конца боя: из «Итогов боёв» (отменённое не в счёт) и из самого боя."""
        db = get_db()
        evs = db.execute("SELECT e.* FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id"
                         " WHERE e.combat_id = ? AND COALESCE(l.undone, 0) = 0", (cb["id"],)).fetchall()
        hits = [e for e in evs if e["effect"] == "damage" and e["actor_side"] == "party" and e["target_side"] == "enemy" and e["amount"] > 0]
        heroes = [e for e in (a.combat_state(cid) or {"entries": []})["entries"] if e["kind"] == "pc"]
        out = {"rounds": cb["round"], "healed": sum(e["amount"] for e in evs if e["effect"] == "heal" and e["target_side"] == "party"),
               "kills": sum(1 for e in evs if e["defeated"] and e["target_side"] == "enemy")}
        if heroes:
            out.update(standing=sum(1 for e in heroes if e["hp"] is None or e["hp"] > 0), total=len(heroes))
        if hits:
            top = max(hits, key=lambda e: (e["amount"], e["crit"]))
            best = {"who": top["actor"], "crit": bool(top["crit"])}
            full = {"damage": sum(e["amount"] for e in hits), "best": dict(best, n=top["amount"])}
            if a.campaign_rules(cid)["enemy_hp"] == "numbers":
                out.update(full)
            else:                  # хиты врагов скрыты: число урона выдало бы их — игрокам только имя
                out.update(best=best, gm=full)
        return out

    a.combat_end_data = combat_end

    # ---------------- короткий отдых ----------------
    def rest_heroes(rid):
        """Участники отдыха: сколько хитов было, сколько стало, какие кости потрачены."""
        out = []
        rows = {r["character_id"]: r for r in get_db().execute("SELECT * FROM rest_dice WHERE rest_id = ? ORDER BY id", (rid,))}
        if not rows:
            return out
        chars = {c["id"]: c for c in a.load_characters("c.id IN (%s)" % ",".join("?" * len(rows)), tuple(rows))}
        for chid, r in rows.items():
            ch = chars.get(chid)
            if ch is None:
                continue
            st = a.load_char_state(chid)
            ctx = a.char_ctx(ch)
            die, con, left, durable = a.hit_dice_info(ch, st)
            pools = a.hit_dice_pools(ch, st)
            hp, dice = a.tracker.current_hp(st, ctx), [d["heal"] for d in json.loads(r["dice"] or "[]") if d.get("locked")]      # с прибавками черт (feat_dice.py)
            hp0 = r["hp0"] if r["hp0"] is not None else max(0, (hp or 0) - sum(dice))
            out.append({"id": chid, "owner": ch["owner_id"], "entry": r, "name": ch["name"], "av": photo(ch["portrait"]), "die": die, "con": con, "left": left, "pools": pools if len(pools) > 1 else None,
                        "min": 2 * con if durable else 0, "hp0": hp0, "hp1": hp, "max": a.tracker.max_hp(st, ctx), "dice": dice, "done": bool(r["done"]), "food": a.rest_food(rid, json.loads(r["dice"] or "[]")),
                        "rec": a.rest_recovery(rid, ch, st, ctx), "back": json.loads(r["back"] or "[]")})
        return out

    def rest_live(cids, uid=None, admin=False):
        """Идущие короткие отдыхи для сцены «Привал»: mine — свои герои, gm — можно завершить за всех."""
        out = []
        if not cids:
            return out
        for r in get_db().execute("SELECT * FROM rests WHERE status = 'open' AND kind = 'short' AND campaign_id IN (%s)" % ",".join("?" * len(cids)), list(cids)):
            heroes = rest_heroes(r["id"])
            first = next((h["id"] for h in heroes if h["owner"] == uid), None) if uid is not None and not admin else None
            pals = a.pal_rest_scene(r, uid) if first is not None else []             # напарники — у первого своего героя
            out.append({"key": f"rest-{r['id']}", "id": r["id"], "gm": admin, "close": url_for("rest_close", rid=r["id"]) if admin else "",
                        "heroes": [dict({k: h[k] for k in ("id", "name", "av", "done")}, **({k: h[k] for k in ("die", "con", "left", "min", "food", "rec", "pools")} | ({"pals": pals} if pals and h["id"] == first else {}) | {"url": url_for("rest_dice", rid=r["id"], chid=h["id"]), "kits": a.medkit_need(r["campaign_id"], h["entry"])}
                                        if uid is not None and not admin and h["owner"] == uid else {})) for h in heroes]})
        return out

    def rest_done(cid, rid):
        """Отдохнули все или Мастер завершил привал: итог у каждого героя. Что вернулось, кроме хитов (back), увидит только хозяин (fx_rows)."""
        a.fx_event(cid, "rest-done", rid=rid, heroes=[{"name": h["name"], "av": h["av"], "hp0": h["hp0"], "hp1": h["hp1"] or 0, "max": h["max"] or 1,
                                                       "dice": h["dice"], "die": f"к{h['die']}", "o": h["owner"], "back": h["back"]} for h in rest_heroes(rid)])

    a.rest_live, a.rest_done_event = rest_live, rest_done

    # ---------------- путь по карте мира ----------------
    def travel_event(m, prev, label, x, y, start, trip, road=False):
        """Отряд перешёл на новое место опубликованной карты. prev — прошлый шаг пути, trip — расчёт перехода
        (turntables/travel.py) или None. Без расчёта сцена идёт, только пока идёт сессия: иначе Мастер, который
        расставляет путь заранее, смотрел бы её на каждый шаг. road — день пути (turntables/journey.py): Мастер ведёт отряд
        день за днём в своём окне, ему сцену не показываем (app.live)."""
        cid = m["campaign_id"]
        if not m["published"] or prev is None or not (trip or (label and a.running_session(cid))):
            return
        a.fx_event(cid, "travel", map=m["id"], src=url_for("map_file", mid=m["id"], v="screen2048", r=a.world_file(m)[:8] if a.world_file else None, fog=a.fog_sig(m)), w=m["w"], h=m["h"],
                   a=[prev["x"], prev["y"]], b=[x, y], **{"from": prev["label"] or "", "to": label},
                   days=trip["days"] if trip else 0, date=trip_days(start, trip["minutes"], trip["days"], a.cal_cfg(cid)) if trip else [], **({"road": 1} if road else {}), **words(m))

    def words(m):
        """Надписи Мастера поверх карты — глазами отряда. Страница грузит их рисование, только когда они есть (static/fx-table.js, real)."""
        w = a.labels_of(m)
        return {"labels": {**w, "js": [a.asset("mapfonts.js"), a.asset("maplabels.js")]}} if w["rows"] else {}

    def travel_map_shown(cid, mid):
        """Телевизору можно отдать картинку карты: по ней только что прошёл отряд (сцена travel)."""
        return any(json.loads(r["data"] or "{}").get("map") == mid for r in get_db().execute(
            "SELECT data FROM fx_events WHERE campaign_id = ? AND kind = 'travel' AND created_at >= datetime('now', 'localtime', ?)",
            (cid, f"-{a.FX_TTL * 2} seconds")))

    a.travel_event, a.travel_map_shown = travel_event, travel_map_shown
