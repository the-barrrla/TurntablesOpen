"""Еда и голод на сайте: котёл отряда, вода, порча, дни без еды. Сами правила — turntables/food_rules.py,
настройки кампании — party_rules["food"], таверна — turntables/food_tavern.py.

Как устроено:
- сытость вещи — food_rules.food_of: своя (data["food"]) или из справочника; приготовлено — data["made"], минуты мира (без календаря —
  data["made_d"], по ночам отряда). Отметку ставит первый же сдвиг часов: до него еда свежая. Каждая партия — своя строка сумки.
- котёл собирается сам из сумок и общей добычи (food_rules.auto_pot) и меняется вместе с ними, пока его не поправили: тогда в food_state
  лежит pot = {стол: {партия: штук}}. Стол — «all» на весь отряд или «pc:7», когда считает каждый сам; тайный герой ест отдельно.
- съедается котёл в конце долгого отдыха (supper из rest_night.finish, ночёвки в дороге — тоже). Не хватило — строка ложится Мастеру
  на решение (food_state due): дни без еды и истощение пишутся только его нажатием.
- вода: где отряд, сайт берёт с дороги (местность отрезка) или с карты (последняя точка); Мастер меняет одним нажатием, и это держится,
  пока отряд не ушёл дальше. Где вода рядом есть, посуда полна.

Кто что видит: общий счёт котла — весь отряд; голод героя (сколько съел, дни без еды) — его игрок и Мастер; место — Мастер, игроки
знают только, есть ли рядом вода. Телевизору не отдаётся ничего.

Хранится: food_state (id = кампания) — {"pot", "due", "place", "here", "skip", "day"}; у существ — трекер, state["food"].
Подключение: SCHEMA — в init_db, install(app_module) — в конце app.py, после дороги.
"""
import json
import math

from flask import abort, g, jsonify, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import food_rules as R
from turntables import inventory as I
from turntables import journey_rules
from turntables import tracker as T
from turntables import world_calendar as wcal

SCHEMA = """
CREATE TABLE IF NOT EXISTS food_state (            -- еда и вода кампании (turntables/food.py)
    id   INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    data TEXT NOT NULL DEFAULT '{}'
);
"""
DAY = 1440
FED_LODGING = {"poor", "modest", "comfortable", "wealthy", "aristo"}        # образ жизни от «Бедного» уже с едой (Книга игрока, глава 5)
NO_EAT_RACES = {"warforged", "manikin", "reborn"}
NO_EAT_TYPES = ("нежить", "конструкт", "элементал")
PURIFY = "purify-food-and-drink"


def jload(raw):
    try:
        d = json.loads(raw or "{}")
    except (TypeError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def dumps(d):
    return json.dumps(d, ensure_ascii=False)


class Stop(Exception):
    """Действие нельзя выполнить; текст — человеку."""


class Ctx:
    """Кампания глазами этого запроса: настройки, числа, состояние еды и часы."""


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("food_state",)          # отмена ужина (restore_snapshot)

    # ------------------------------------------------------------------ состояние
    def load(cid):
        row = get_db().execute("SELECT data FROM food_state WHERE id = ?", (cid,)).fetchone()
        d = jload(row["data"]) if row else {}
        for k in ("pot", "skip", "due"):
            if not isinstance(d.get(k), dict):
                d[k] = {}
        return d

    def save(cid, st):
        get_db().execute("INSERT INTO food_state (id, data) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                         (cid, dumps({k: v for k, v in st.items() if v not in (None, {}, "")})))

    def ctx_of(cid, at=None):
        c = Ctx()
        r = a.campaign_rules(cid)
        c.cid, c.rules, c.nums, c.st = cid, r["food"], r["nums"], load(cid)
        c.on, c.wet = c.rules["mode"] != "off", c.rules["water"] != "off"
        c.norm = int(c.nums["food_norm"]) if c.rules["mode"] != "rations" else R.NORM
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        c.cal = wt is not None
        c.now, c.made = (wt if at is None else at, "made") if c.cal else (int(c.st.get("day") or 0) * DAY, "made_d")
        c.place = where(c)
        return c

    # ------------------------------------------------------------------ где отряд и есть ли там вода
    def spot(cid):
        """Место без правок Мастера: {"key" — пока он тот же, правка держится; "land" — по нему считаются дни; "name", "water", "src"}."""
        row = a.journey_on_road(cid)
        if row is not None:
            d = jload(row["data"])
            legs = d.get("legs") or []
            if legs:
                i = min(int(d.get("leg") or 0), len(legs) - 1)
                t = legs[i].get("t") if legs[i].get("t") in journey_rules.TERRAIN else "road"
                return {"key": f"j{row['id']}:{i}", "land": f"j{row['id']}:{t}", "name": journey_rules.TERRAIN[t]["name"], "water": t not in R.DRY,
                        "src": "road", "warm": a.road_temp(cid)}
        p = a.lodging_place(cid)
        last = get_db().execute("SELECT MAX(p.id) FROM map_path p JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ?", (cid,)).fetchone()[0]
        if p and last:
            dry = p["kind_name"] == a.MAP_KINDS["dungeon"][0].lower()
            return {"key": f"p{last}", "land": f"p{last}", "name": p["title"] or p["kind_name"].capitalize(), "water": not dry, "src": "map", "warm": None}
        return {"key": "0", "land": "0", "name": "", "water": True, "src": "", "warm": None}

    def where(c):
        """Место с правкой Мастера; "days" — который день отряд здесь, "hot" — жарко."""
        s = spot(c.cid)
        own = c.st.get("place") if isinstance(c.st.get("place"), dict) and c.st["place"].get("key") == s["key"] else {}
        named = R.PLACE.get(own.get("id"))
        if named:
            s.update(name=named["name"], water=named["water"], land=s["land"] + ":" + named["id"], src="hand")
        if own.get("water") is not None:
            s["water"] = bool(own["water"])
        s["hot"] = bool(own["hot"]) if own.get("hot") is not None else s["warm"] is not None and s["warm"] >= R.HOT_AT
        s["own"], s["id"] = bool(own), own.get("id") or ""
        here = c.st.get("here") or {}
        s["days"] = max(1, c.now // DAY - here["day"] + 1) if here.get("key") == s["land"] and isinstance(here.get("day"), int) else 1
        return s

    def place_text(p):
        """«Пустыня, 2-й день» — только Мастеру."""
        return (p["name"] or "Место не отмечено") + (f", {p['days']}-й день" if p["days"] > 1 and p["name"] else "")

    # ------------------------------------------------------------------ часы: возраст еды и дни на месте
    def stamp(c, at):
        """До сдвига часов отметить, когда появилась еда без отметки: раньше она была свежей."""
        if not (c.on and c.rules["rot"]):
            return
        db = get_db()
        rows = [("items", r) for r in db.execute("SELECT i.id, i.name, i.data FROM items i JOIN characters h ON h.id = i.owner_id AND i.owner_kind = 'pc'"
                                                 " WHERE h.campaign_id = ? AND i.qty > 0", (c.cid,))]
        rows += [("loot", r) for r in db.execute("SELECT id, name, data FROM loot WHERE campaign_id = ? AND qty > 0", (c.cid,))]
        for table, r in rows:
            d = jload(r["data"])
            f = R.food_of(r["name"], d, I.GEAR)
            if f and f["days"] and d.get(c.made) is None:
                d[c.made] = int(at)
                db.execute(f"UPDATE {table} SET data = ? WHERE id = ?", (dumps(d), r["id"]))

    def touch_here(c, at):
        key = c.place["land"]
        if (c.st.get("here") or {}).get("key") != key:
            c.st["here"] = {"key": key, "day": int(at) // DAY}
            save(c.cid, c.st)

    def weather_rot(c, old, new):
        """Переключатель «Погода влияет на порчу»: в жару еда стареет вдвое быстрее, в мороз — не стареет."""
        warm = c.place["warm"]
        shift = (new - old) * (-1 if c.place["hot"] else 1 if warm is not None and warm <= 0 else 0)
        if not (c.on and c.rules["rot"] and c.rules["rot_sky"] and shift):
            return
        db, snap = get_db(), g.get("clock_snap")
        for x in db.execute("SELECT i.id, i.data FROM items i JOIN characters h ON h.id = i.owner_id AND i.owner_kind = 'pc' WHERE h.campaign_id = ?"
                            " AND i.data LIKE '%\"made\"%'", (c.cid,)).fetchall():
            d = jload(x["data"])
            if isinstance(d.get("made"), int):
                if snap:
                    snap.item(x["id"])
                d["made"] += shift
                db.execute("UPDATE items SET data = ? WHERE id = ?", (dumps(d), x["id"]))

    def clock_moved(cid, old, new):
        if old is None or new is None or new <= old or (cid, old, new) in g.setdefault("food_clock", set()):
            return
        g.food_clock.add((cid, old, new))
        c = ctx_of(cid, at=old)
        if c.on or c.wet:
            stamp(c, old)
            touch_here(c, old)
            weather_rot(c, old, new)

    prev_moved, prev_passed = a.world_time_moved, a.clock_passed

    def moved(cid, old, new):
        clock_moved(cid, old, new)
        return prev_moved(cid, old, new)

    def passed(cid, old, new):
        clock_moved(cid, old, new)
        return prev_passed(cid, old, new)

    a.world_time_moved, a.clock_passed = moved, passed

    # ------------------------------------------------------------------ едоки
    def con_of(ch):
        return next((a.dnd_data.mod(x["score"]) for x in ch["calc"]["abilities"] if x["id"] == "con"), 0)

    def fasting(ch, items):
        """Почему герою не нужна еда, или ""."""
        calc = ch["calc"]
        if (calc.get("race") or {}).get("id") in NO_EAT_RACES:
            return calc["race_name"]
        if a.multiclass.lv(calc, "monk", "Безвременное тело") >= 15:
            return "Безвременное тело"
        worn = next((i["name"] for i in items if "не нужно есть" in str(i["data"].get("effect") or "").lower() and i["data"].get("attuned")), "")
        return worn

    def mon_of(row):
        d = jload(row["data"])
        return (a.bestiary.get(d["statblock"], get_db()) if d.get("statblock") else None) or {}

    def eater(c, key, name, st, con, pb, owner, no, **more):
        ate, fine = R.ate_today(st, c.now)
        f = st.get("food") or {}
        skip = c.st["skip"].get(key)
        return {"key": key, "name": name, "ate": ate, "fine": fine, "off": f.get("off", 0), "con": con, "pb": pb, "owner": owner,
                "lim": R.limit(int(c.nums["food_days"]), con), "why": no, "skip": bool(no) if skip is None else bool(skip), **more}

    def heroes_of(cid):
        return [ch for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["status"] == "alive"]

    def eaters(c):
        """Все, кто ест: герои, напарники и НПС отряда — по настройке."""
        out = []
        for ch in heroes_of(c.cid):
            items = a.load_items(ch["id"])
            out.append(eater(c, f"pc:{ch['id']}", ch["name"], a.load_char_state(ch["id"]), con_of(ch), ch["calc"]["prof_n"], ch["owner_id"],
                             fasting(ch, items), ch=ch, items=items, secret=ch["veiled"]))
        for r in get_db().execute("SELECT * FROM npcs WHERE campaign_id = ? AND companion = 1 ORDER BY name COLLATE NOCASE", (c.cid,)).fetchall():
            pal = a.pal_of(r)
            if a.pal_dead(r["id"]) or not c.rules["pals" if pal else "npcs"]:
                continue
            mon = {} if pal else mon_of(r)
            ab = mon.get("ab") or []
            con = pal["mods"]["con"] if pal else a.dnd_data.mod(ab[2]) if len(ab) > 2 and str(ab[2]).lstrip("-").isdigit() else 0
            typ = str(mon.get("type") or "").lower()
            out.append(eater(c, f"npc:{r['id']}", r["name"], a.load_npc_state(r["id"]), con, (pal or {}).get("sb", {}).get("pb") or mon.get("pb") or 2,
                             pal["lead"] if pal else None, "не ест: " + typ if any(t in typ for t in NO_EAT_TYPES) else "", row=r, pal=pal, secret=False))
        return out

    def seen_people(c):
        """Едоки для показа: на странице «Отряд» они нужны несколько раз подряд."""
        if request.method != "GET":
            return eaters(c)
        got = g.setdefault("food_people", {})
        if c.cid not in got:
            got[c.cid] = eaters(c)
        return got[c.cid]

    def tables(c, people=None):
        """Столы: общий котёл или свой у каждого героя (с ним ест его напарник). Тайный герой — всегда отдельно."""
        people = eaters(c) if people is None else people
        heroes, rest = [e for e in people if e.get("ch")], [e for e in people if not e.get("ch")]
        if c.rules["mode"] in ("pot", "off"):
            common = [e for e in heroes if not e["secret"]]
            out = [{"key": "all", "eaters": common + rest, "heroes": common, "loot": True, "owner": None}] if common or rest else []
            return out + [{"key": e["key"], "eaters": [e], "heroes": [e], "loot": False, "owner": e["owner"]} for e in heroes if e["secret"]]
        out, fed = [], set()
        for e in heroes:
            mine = [p for p in rest if p["owner"] is not None and p["owner"] == e["owner"] and p["key"] not in fed]
            fed |= {p["key"] for p in mine}
            out.append({"key": e["key"], "eaters": [e] + mine, "heroes": [e], "loot": False, "owner": e["owner"]})
        return out

    # ------------------------------------------------------------------ еда в сумках
    def lot(c, ident, name, data, qty, owner):
        food = R.food_of(name, data, I.GEAR)
        ration = R.is_ration(name, data)
        if food is None or qty <= 0 or (c.rules["mode"] == "rations" and not ration):
            return None
        made = data.get(c.made)
        left = R.left_days(food, max(0, c.now - made) / DAY if isinstance(made, int) else 0) if c.rules["rot"] else None
        rec = I.GEAR.get(data.get("srd") or "") or {}
        return {"id": ident, "name": name, "pts": R.NORM if c.rules["mode"] == "rations" else food["pts"], "qty": qty, "left": left, "food": food,
                "q": food["q"] if c.rules["quality"] else 2, "ration": ration, "drink": bool((rec.get("food") or {}).get("drink")), "data": data, "owner": owner}

    def bag(c, e):
        return [x for i in e["items"] if (x := lot(c, f"i{i['id']}", i["name"], i["data"], i["qty"], e))]

    def chest(c):
        """Еда в общей добыче."""
        return [x for r in get_db().execute("SELECT * FROM loot WHERE campaign_id = ? ORDER BY id", (c.cid,))
                if (x := lot(c, f"l{r['id']}", r["name"], jload(r["data"]), r["qty"], None))]

    def calc(c, t):
        """Стол целиком: норма, съедено днём, что в котле, сколько ещё нужно."""
        eat = [e for e in t["eaters"] if not e["skip"]]
        lots = [x for e in t["heroes"] for x in bag(c, e)] + (chest(c) if t["loot"] else [])
        needs = {e["key"]: max(0, c.norm - e["ate"]) for e in eat}
        need, raw = sum(needs.values()), c.st["pot"].get(t["key"])
        put = R.clamp_pot(raw, lots) if isinstance(raw, dict) else R.auto_pot(lots, need)
        by = {x["id"]: x for x in lots}
        return {"eat": eat, "lots": lots, "by": by, "needs": needs, "need": need, "put": put, "norm": c.norm * len(eat), "edited": isinstance(raw, dict),
                "day": sum(min(c.norm, e["ate"]) for e in eat), "got": sum(by[i]["pts"] * n for i, n in put.items())}

    # ------------------------------------------------------------------ вода с собой
    def skins(c, t):
        """Посуда стола: (сколько воды с собой, сколько влезает, [предметы]). Рядом вода — всё полно."""
        have, cap, rows = 0.0, 0.0, []
        src = [(f"i{i['id']}", i["name"], i["data"], i["qty"]) for e in t["heroes"] for i in e["items"]]
        if t["loot"]:
            src += [(f"l{r['id']}", r["name"], jload(r["data"]), r["qty"]) for r in get_db().execute("SELECT * FROM loot WHERE campaign_id = ?", (c.cid,))]
        for ident, name, data, qty in src:
            one = R.skin_of(name, data) if qty > 0 else None
            if one is None:
                continue
            if one == math.inf:
                return math.inf, math.inf, []
            full = one * qty
            now = full if c.place["water"] or not isinstance(data.get("water"), (int, float)) else max(0.0, min(full, float(data["water"])))
            have, cap = have + now, cap + full
            rows.append({"id": ident, "data": data, "now": now, "full": full})
        return have, cap, rows

    def write_item(ident, data=None, qty=None, snap=None):
        """Строка сумки (i7) или добычи (l7): новые данные или остаток; съеденное до конца исчезает."""
        table, rid, db = "items" if ident[0] == "i" else "loot", int(ident[1:]), get_db()
        if snap:
            snap.item(rid) if table == "items" else snap.row("loot", rid)
        if data is not None:
            db.execute(f"UPDATE {table} SET data = ? WHERE id = ?", (dumps(data), rid))
        if qty is not None:
            db.execute(f"DELETE FROM {table} WHERE id = ?", (rid,)) if qty <= 0 else db.execute(f"UPDATE {table} SET qty = ? WHERE id = ?", (qty, rid))

    def fill_skins(rows, snap=None):
        for x in rows:
            if x["data"].get("water") is not None:
                write_item(x["id"], {k: v for k, v in x["data"].items() if k != "water"}, snap=snap)

    def pour(rows, gal, snap):
        """Выпить столько галлонов из посуды: сперва из самой пустой."""
        for x in sorted(rows, key=lambda x: x["now"]):
            take = min(x["now"], gal)
            gal -= take
            if take:
                write_item(x["id"], dict(x["data"], water=round(x["now"] - take, 3)), snap=snap)

    # ------------------------------------------------------------------ состояние существа
    def body(key):
        """«pc:7» → (состояние, контекст трекера, сохранить, снимок)."""
        kind, _, ref = key.partition(":")
        if kind == "pc":
            ch = a.get_character(int(ref))
            return a.load_char_state(ch["id"]), a.char_ctx(ch), lambda st: a.save_char_state(ch["id"], st), lambda snap: snap.char(ch["id"])
        row = get_db().execute("SELECT * FROM npcs WHERE id = ?", (int(ref),)).fetchone()
        return a.load_npc_state(row["id"]), a.npc_ctx(row), lambda st: a.save_npc_state(row["id"], st), lambda snap: snap.npc(row["id"])

    def put_food(st, **kw):
        f = R.clean_state({**(st.get("food") or {}), **kw})
        if f:
            st["food"] = f
        else:
            st.pop("food", None)

    def poison(st, ctx, notes):
        """Отравлен до утра: до конца следующего долгого отдыха."""
        T.add_condition(st, ctx, "poisoned", None, None, notes)
        if any(x["key"] == "poisoned" for x in st["conditions"]):
            put_food(st, sick=True)

    def tell(uid, text, url):
        if uid and (a.current_user() or {"id": None})["id"] != uid:
            get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (uid, text[:400], url, a.now()))

    def private(cid, owner, lines, snap=None):
        """Голод видят только игрок героя и Мастер."""
        a.log_event(cid, lines, kind="item", gm_only=owner is None, private_to=owner, undo=snap.dump() if snap else None)

    def ask_save(c, e, what, dc, note):
        """Спасбросок Телосложения окном у игрока; без игрока и за НПС — Мастеру строкой."""
        if e.get("ch") and not any(jload(r["meta"]).get("food") == what for r in get_db().execute(
                "SELECT r.meta FROM roll_requests r JOIN roll_request_to t ON t.request_id = r.id WHERE r.closed = 0 AND t.die1 IS NULL"
                " AND t.character_id = ? AND r.campaign_id = ?", (e["ch"]["id"], c.cid))):
            a.road_ask(c.cid, e["ch"], "save", "con", note, {"food": what, "who": e["key"]}, dc=dc)
        elif not e.get("ch"):
            a.log_event(c.cid, f"⚠ {e['name']}: {note.lower()}. Спасбросок Телосложения Сл {dc}, провал: "
                        + ("отравление до утра." if what == "bad" else "истощение."), kind="note", gm_only=True)

    def bad_food(c, people):
        """Кто-то съел испорченное."""
        if c.rules["bad"] == "save":
            for e in people:
                ask_save(c, e, "bad", int(c.nums["food_dc"]), "Испорченная еда")
        elif c.rules["bad"] == "ask":
            a.log_event(c.cid, "⚠ Съедено испорченное: " + ", ".join(e["name"] for e in people) + ". Последствия решаете вы.", kind="note", gm_only=True)
            a.notify_admins("Съедено испорченное: " + ", ".join(e["name"] for e in people), url_for("party", cid=c.cid), cid=c.cid)

    def answered(cid, meta, total, dc, chid):
        """Ответ на просьбу о спасброске (app.roll_answer)."""
        if meta.get("food") not in ("bad", "water") or dc is None or total >= dc:
            return
        st, ctx, keep, shot = body(f"pc:{chid}")
        snap, notes = a.Snapshot(), []
        shot(snap)
        if meta["food"] == "bad":
            poison(st, ctx, notes)
            notes = notes or [f"{ctx.name}: испорченная еда, отравление до утра"]
        else:
            st["exhaustion"] = min(6, st["exhaustion"] + int(meta.get("n") or 1))
            notes = [f"{ctx.name}: не хватило воды, истощение {st['exhaustion']}"]
        keep(st)
        private(cid, a.get_character(chid)["owner_id"], notes, snap)

    a.ROLL_HOOKS.append(answered)

    # ------------------------------------------------------------------ ужин в конце долгого отдыха
    def supper(cid, nights, snap, at, lodging=None, pals=(), hp0=None):
        """Съесть котёл и выпить воду. nights — [(герой, состояние до отдыха, после, хиты в начале)], pals — id отдыхавших напарников.
        Меняет состояния «после» на месте и сохраняет их. → строки в общую запись отдыха; личные кладёт в g.food_notes."""
        c = ctx_of(cid, at=at)
        after = {f"pc:{ch['id']}": (ch, old, st, hp) for ch, old, st, hp in nights}
        if not (c.on or c.wet):
            return []
        stamp(c, c.now)
        touch_here(c, c.now)
        snap.row("food_state", cid)
        inn, notes = (lodging or {}).get("level") in FED_LODGING, []
        slept = set(after) | {f"npc:{i}" for i in pals}
        due = c.st["due"] if c.st["due"].get("rows") else {"nights": 0, "rows": {}}
        for t in tables(c, [e for e in eaters(c) if e["key"] in slept or (e.get("row") and not e.get("pal"))]):
            m = calc(c, t)
            if not m["eat"]:
                continue
            lines = eat_table(c, t, m, after, snap, inn, due, hp0 or {}) if c.on else []
            lines += drink_table(c, t, m, snap, inn, due) if c.wet else []
            if t["key"] == "all":
                notes += lines
            else:
                g.setdefault("food_notes", []).append((t["owner"], lines))
        c.st["pot"] = {}
        if not c.cal:
            c.st["day"] = int(c.st.get("day") or 0) + 1
        if due["rows"]:
            due["nights"] += 1
            c.st["due"] = due
            g.food_due = True
        save(cid, c.st)
        return notes

    def units(c, n):
        """Очки или рационы числом: 27 или 2,5."""
        n = n / R.NORM if c.rules["mode"] == "rations" else n
        return f"{round(n, 1):g}".replace(".", ",")

    def portions(n):
        return "рациона" if round(n, 1) % 1 else R._many(int(round(n, 1)), "рацион", "рациона", "рационов")

    def due_row(due, e):
        return due["rows"].setdefault(e["key"], {"name": e["name"], "add": 0, "owner": e["owner"]})

    def eat_table(c, t, m, after, snap, inn, due, hp0):
        """Ужин одного стола. → строки лога."""
        fine, bad, eaten = 0, False, []
        for ident, n in ({} if inn else m["put"]).items():
            x = m["by"][ident]
            write_item(ident, qty=x["qty"] - n, snap=snap)
            fine += x["pts"] * n if x["q"] >= R.FINE else 0
            bad = bad or R.spoiled(x["left"])
            eaten.append(x["name"] + (f" ×{n}" if n > 1 else ""))
        got, treat = R.share(m["got"], m["needs"]), R.share(fine, m["needs"])
        short = 0
        for e in m["eat"]:
            st, _, keep, shot = (after[e["key"]][2], None, lambda s, i=e["ch"]["id"]: a.save_char_state(i, s), lambda s, i=e["ch"]["id"]: s.char(i)) \
                if e.get("ch") else body(e["key"])
            shot(snap)
            add = 0 if inn else R.hungry(e["ate"] + got[e["key"]], c.norm)
            if e["key"] in due["rows"] and not add:
                due["rows"][e["key"]]["fed"] = True
            put_food(st, ate=0, fine=0, at=None, treat=False, off=e["off"] if add else 0)
            if not add and not inn and c.rules["good"] and c.rules["quality"] and treat[e["key"]] >= c.norm / 2:
                st["temp"] = max(st["temp"], int(e["pb"]))
            keep(st)
            if add:
                short += 1
                if c.rules["short_days"] or c.rules["short_rest"]:
                    r = due_row(due, e)
                    r["add"] += add
                    r.pop("fed", None)
                    if e.get("ch"):
                        _, old, new, hp = after[e["key"]]
                        r["was"] = {"hp": hp, "slots": old["slots_used"], "pact": old["pact_used"]}
                        r["back"] = r.get("back", 0) + max(0, old["exhaustion"] - new["exhaustion"])
                    elif str(e["row"]["id"]) in hp0:
                        r["was"] = {"hp": hp0[str(e["row"]["id"])], "slots": {}, "pact": 0}
        if bad:
            bad_food(c, m["eat"])
        if inn:
            return ["🍲 Ужин на постоялом дворе."]
        total = m["day"] + m["got"]
        due.update(got=due.get("got", 0) + min(total, m["norm"]) if t["key"] == "all" else due.get("got", 0),
                   norm=due.get("norm", 0) + (m["norm"] if t["key"] == "all" else 0))
        head = "🍲 Ужин: " + (units(c, total) + " из " + units(c, m["norm"]) + ("" if not short else ", не хватило " + units(c, m["norm"] - total) if total < m["norm"] else "")) + "."
        return [head + (" Съедено: " + ", ".join(eaten) + "." if eaten else "")]

    def drink_table(c, t, m, snap, inn, due):
        have, _, rows = skins(c, t)
        need = R.water_need(c.rules, c.nums, c.place["hot"]) * len(m["eat"])
        if c.place["water"] or inn or have == math.inf or not need:
            fill_skins(rows, snap)
            return []
        out = R.thirst(have / need)
        pour(rows, min(have, need), snap)
        if out:
            for e in m["eat"]:
                due_row(due, e)["water"] = "exh" if "exh" in (out, due_row(due, e).get("water")) else "save"
        return [f"💧 Вода: выпито {R.gal_text(min(have, need)).rsplit(' ', 1)[0]} из {R.gal_text(need).rsplit(' ', 1)[0]} {'галлона' if need < 2 else 'галлонов'}, осталось {R.gal_text(max(0, have - need))}."]

    def rest_tell(cid):
        """Личные строки ужина и напоминание Мастеру — после общей записи отдыха (у неё отмена)."""
        for owner, lines in g.pop("food_notes", []):
            a.log_event(cid, lines, kind="rest", gm_only=owner is None, private_to=owner)
        if g.pop("food_due", False):
            a.log_event(cid, "⚠ Еды или воды не хватило. Последствия ждут вашего решения.", kind="note", gm_only=True)

    a.food_supper, a.food_rest_tell = supper, rest_tell

    # ------------------------------------------------------------------ «Отряд недоел»: решение Мастера
    def due_view(c):
        """Окно Мастера: кто и чего не добрал, что с ним станет. None — решать нечего."""
        due = c.st["due"]
        if not due.get("rows"):
            return None
        rows = []
        for key, r in due["rows"].items():
            try:
                st, ctx, _, _ = body(key)
            except Exception:           # героя или НПС уже убрали
                continue
            e_con = con_of(a.get_character(int(key[3:]))) if key.startswith("pc:") else next((e["con"] for e in eaters(c) if e["key"] == key), 0)
            lim, off = R.limit(int(c.nums["food_days"]), e_con), (st.get("food") or {}).get("off", 0)
            new, lv = R.after(off, r["add"] if c.rules["short_days"] else 0, lim)
            exh = lv + (r.get("back", 0) if r["add"] and c.rules["short_days"] else 0)
            has = st["exhaustion"]
            thirsty = r.get("water") or ""
            double = 2 if has + exh > 0 else 1
            rows.append({"key": key, "name": r["name"], "add": r["add"], "off": new, "lim": lim, "exh": exh, "now": has,
                         "days": R.days_text(new) if r["add"] and c.rules["short_days"] else "", "edge": not lv and r["add"] and new >= lim - .5,
                         "ticks": [1 if i + 1 <= new else .5 if i + .5 <= new else 0 for i in range(lim)], "half": bool(r["add"] and c.rules["short_rest"] and r.get("was")),
                         "water": thirsty, "dry": double, "pc": key.startswith("pc:"), "fed": bool(r.get("fed"))})
        if not rows:
            return None
        got, norm = due.get("got", 0), due.get("norm", 0)
        return {"rows": rows, "nights": due.get("nights", 1), "got": units(c, got), "norm": units(c, norm), "pct": round(got / norm * 100) if norm else 0,
                "miss": units(c, max(0, norm - got)), "dc": int(c.nums["water_dc"]), "food": any(r["add"] for r in rows), "dry": any(r["water"] for r in rows)}

    def half_rest(st, ctx, was):
        """Неполный отдых: вернулась половина хитов и ячеек."""
        top, hp = T.max_hp(st, ctx), T.current_hp(st, ctx)
        if top and hp is not None and was.get("hp") is not None and hp > was["hp"]:
            st["hp"] = min(hp, was["hp"] + (top - was["hp"]) // 2)
        for k, n in (was.get("slots") or {}).items():
            st["slots_used"][k] = max(st["slots_used"].get(k, 0), math.ceil(n / 2))
        st["pact_used"] = max(st["pact_used"], math.ceil((was.get("pact") or 0) / 2))

    def settle(c, forgive, dice):
        """«Записать всем»: forgive — кого простить, dice — к20 спасброска от жажды за тех, у кого нет игрока."""
        view = due_view(c)
        if view is None:
            raise Stop("Решать уже нечего.")
        snap, lines, asks = a.Snapshot().row("food_state", c.cid), [], []
        people = {e["key"]: e for e in eaters(c)}
        for r in view["rows"]:
            if r["key"] in forgive or r["key"] not in people:
                continue
            e, raw = people[r["key"]], c.st["due"]["rows"][r["key"]]
            st, ctx, keep, shot = body(r["key"])
            shot(snap)
            said, up = [], r["exh"]
            if r["add"] and c.rules["short_days"]:
                put_food(st, off=0 if r["fed"] else r["off"])
                said.append("без еды " + r["days"])
            if r["half"]:
                half_rest(st, ctx, raw["was"])
                said.append("отдых неполный: половина хитов и ячеек")
            if r["water"] == "exh":
                up += r["dry"]
                said.append("почти без воды")
            elif r["water"] == "save":
                d20 = dice.get(r["key"])
                if d20 is not None:
                    total = d20 + ctx.con_save if getattr(ctx, "con_save", None) is not None else d20 + e["con"]
                    up += r["dry"] if total < view["dc"] else 0
                    said.append(f"мало воды: {total} против Сл {view['dc']}, " + ("провал" if total < view["dc"] else "успех"))
                elif e.get("ch"):
                    asks.append((e, r["dry"]))
            if up:
                st["exhaustion"] = min(6, st["exhaustion"] + up)
                said.append(f"истощение {st['exhaustion']}")
            keep(st)
            if said:
                lines.append((e["owner"], f"{r['name']}: " + ", ".join(said)))
        c.st["due"] = {}
        save(c.cid, c.st)
        a.log_event(c.cid, ["🍲 Недоедание и жажда записаны."] + [text for _, text in lines] if lines else "🍲 Недоедание прощено.",
                    kind="rest", gm_only=True, undo=snap.dump())
        for owner, text in lines:
            if owner:
                a.log_event(c.cid, text, kind="rest", private_to=owner)
                tell(owner, text, url_for("party", cid=c.cid))
        for e, n in asks:
            a.road_ask(c.cid, e["ch"], "save", "con", "Мало воды", {"food": "water", "who": e["key"], "n": n}, dc=view["dc"])
        return "Записано."

    # ------------------------------------------------------------------ съесть, выбросить, отдать
    def find_lot(c, ident, people):
        for e in people:
            for x in bag(c, e) if e.get("ch") else ():
                if x["id"] == ident:
                    return x
        x = next((x for x in chest(c) if x["id"] == ident), None)
        if x is None:
            raise Stop("Этой еды уже нет.")
        return x

    def mine(e):
        return a.is_admin() or bool(e["owner"]) and e["owner"] == a.current_user()["id"]

    def feed(c, e, pts, fine, snap, notes):
        """Очки в сегодняшний день едока; отличное блюдо на половину нормы сразу даёт временные хиты."""
        st, ctx, keep, shot = body(e["key"])
        shot(snap)
        ate, was_fine = R.ate_today(st, c.now)
        new_fine, treat = was_fine + fine, bool((st.get("food") or {}).get("treat")) and ate > 0
        if c.rules["good"] and c.rules["quality"] and not treat and new_fine >= c.norm / 2:
            st["temp"], treat = max(st["temp"], int(e["pb"])), True
            notes.append(f"{e['name']}: отличная еда, временные хиты {int(e['pb'])}")
        put_food(st, ate=ate + pts, fine=new_fine, at=c.now, treat=treat)
        keep(st)

    def eat(c, people, ident, who):
        x = find_lot(c, ident, people)
        e = next((p for p in people if p["key"] == (who or (x["owner"] or {}).get("key"))), None)
        if e is None or not mine(e) or (x["owner"] and not mine(x["owner"])):
            abort(403)
        bad = R.spoiled(x["left"])
        if bad and c.rules["bad"] == "no":
            raise Stop("Испорченное есть нельзя.")
        snap, notes = a.Snapshot().row("food_state", c.cid), []
        write_item(ident, qty=x["qty"] - 1, snap=snap)
        feed(c, e, x["pts"], x["pts"] if x["q"] >= R.FINE else 0, snap, notes)
        private(c.cid, e["owner"], [f"{e['name']}: съедено «{x['name']}»" + (", испорчено" if bad else "")] + notes, snap)
        if bad:
            bad_food(c, [e])
        return f"Съедено: {x['name']}."

    def drop(c, people, ident):
        x = find_lot(c, ident, people)
        if (x["owner"] and not mine(x["owner"])) or (x["owner"] is None and not a.is_admin()):
            abort(403)
        snap = a.Snapshot()
        write_item(ident, qty=0, snap=snap)
        a.log_event(c.cid, f"{x['owner']['name'] if x['owner'] else 'Общая добыча'}: выброшено «{x['name']}»" + (f" ×{x['qty']}" if x["qty"] > 1 else ""),
                    kind="item", undo=snap.dump())
        return "Выброшено."

    def give(c, people, ident, to, n):
        """Передать еду другому герою отряда."""
        x = find_lot(c, ident, people)
        if x["owner"] is None or not mine(x["owner"]):
            abort(403)
        e = next((p for p in people if p["key"] == to and p.get("ch") and p["key"] != x["owner"]["key"]), None)
        if e is None or (e["secret"] and not mine(e)):
            abort(404)
        n, snap, db = max(1, min(x["qty"], n)), a.Snapshot(), get_db()
        write_item(ident, qty=x["qty"] - n, snap=snap)
        same = next((i for i in e["items"] if i["name"] == x["name"] and i["data"] == x["data"]), None)
        if same:
            write_item(f"i{same['id']}", qty=same["qty"] + n, snap=snap)
        else:
            src = next(i for i in x["owner"]["items"] if f"i{i['id']}" == ident)
            top = db.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (e["ch"]["id"],)).fetchone()[0]
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                             (e["ch"]["id"], src["name"], src["kind"], n, src["weight"], dumps(src["data"]), top, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
        text = f"{x['owner']['name']} → {e['name']}: {x['name']}" + (f" ×{n}" if n > 1 else "")
        a.log_event(c.cid, text, kind="item", undo=snap.dump())
        tell(e["owner"], text, url_for("party", cid=c.cid))
        return "Отдано."

    def found(cid, ch, food, water, snap):
        """Поиск еды в пути удался: к выпавшему — Мудрость. Еда — в сумку, вода — в пустую посуду. → {"food", "water"} для окна дороги."""
        c, wis = ctx_of(cid), next((a.dnd_data.mod(x["score"]) for x in ch["calc"]["abilities"] if x["id"] == "wis"), 0)
        lb, gal, db = max(0, food + wis), max(0, water + wis), get_db()
        if lb:
            rec = I.GEAR["food-forage"]
            _, kind, _, weight, data = I.clean_item(MultiDict(I.catalog_form(rec["name"])))
            top = db.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0]
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                             (ch["id"], rec["name"], kind, lb, weight, dumps(dict(data, **{c.made: int(c.now)})), top, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
        poured = 0.0
        t = next((t for t in tables(c) if any(e["key"] == f"pc:{ch['id']}" for e in t["eaters"])), None)
        if gal and t and not c.place["water"]:
            for x in skins(c, t)[2]:
                add = min(gal - poured, x["full"] - x["now"])
                if add > 0:
                    poured += add
                    write_item(x["id"], dict(x["data"], water=round(x["now"] + add, 3)), snap=snap)
        text = f"{ch['name']}: найдено еды {lb} " + R._many(lb, "порция", "порции", "порций") + f", воды {R.gal_text(gal)}"
        a.log_event(cid, "🥾 " + text, kind="item", undo=snap.dump())
        tell(ch["owner_id"], text, url_for("party", cid=cid))
        return {"food": lb, "water": R.gal_text(gal)}

    a.food_found = found

    def meal(ch, snap=None):
        """Горячая еда повара (turntables/tool_works.py): порция припасов его стола, первым — что скорее испортится.
        → [(название, штук)]; [] — еду в кампании не считают; None — еды не хватает. snap — списать."""
        c = ctx_of(ch["campaign_id"])
        if not c.on:
            return []
        t = next((t for t in tables(c) if any(e["key"] == f"pc:{ch['id']}" for e in t["heroes"])), None)
        lots = {x["id"]: x for x in [x for e in t["heroes"] for x in bag(c, e)] + (chest(c) if t["loot"] else [])} if t else {}
        put = R.auto_pot(list(lots.values()), c.norm)
        if sum(lots[i]["pts"] * n for i, n in put.items()) < c.norm:
            return None
        for i, n in put.items() if snap else ():
            write_item(i, qty=lots[i]["qty"] - n, snap=snap)
        return [(lots[i]["name"], n) for i, n in put.items()]

    a.food_meal = meal

    def purifier(people):
        """Умеет ли кто-то в отряде «Очищение пищи и питья»."""
        return any(PURIFY in dumps(e["ch"]["data"].get("spells") or []) for e in people if e.get("ch"))

    def purify(c, people, ident):
        x = find_lot(c, ident, people)
        if not a.is_admin() and not (purifier(people) and (x["owner"] is None or mine(x["owner"]))):
            abort(403)
        if not R.spoiled(x["left"]):
            raise Stop("Эта еда и так съедобна.")
        snap = a.Snapshot()
        write_item(ident, dict(x["data"], **{c.made: int(c.now - (x["food"]["days"] - 1) * DAY)}), snap=snap)
        a.log_event(c.cid, f"✨ Очищение пищи и питья: «{x['name']}» снова съедобно, до завтра", kind="item", undo=snap.dump())
        return "Снова съедобно, до завтра."

    # ------------------------------------------------------------------ окно предмета
    def form_view(it, ch):
        """Поля «Еда» окна предмета: {"pts", "days", "q", "age"} или None — не еда."""
        food = R.food_of(it["name"], it["data"], I.GEAR)
        if food is None:
            return None
        c = short_ctx(ch["campaign_id"])
        made = it["data"].get(c[1])
        return dict(food, age=max(0, (c[0] - made) // DAY) if isinstance(made, int) else 0)

    def short_ctx(cid):
        """(сейчас, ключ отметки) без остального состояния: окно предмета есть у каждой вещи сумки."""
        got = g.setdefault("food_now", {})
        if cid not in got:
            wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
            got[cid] = (wt, "made") if wt is not None else (int(load(cid).get("day") or 0) * DAY, "made_d")
        return got[cid]

    def aged(cid, f, data):
        """«Прошло дней» из окна предмета: сколько назад это приготовили."""
        if not f.get("food_form"):
            return
        now, key = short_ctx(cid)
        food = R.food_of(f.get("name") or "", data, I.GEAR)
        if food is None or not food["days"]:
            data.pop(key, None)
        elif (f.get("food_age") or "").strip().isdigit():
            data[key] = int(now - min(9999, int(f.get("food_age"))) * DAY)

    a.food_aged = aged

    # ------------------------------------------------------------------ что видно
    def lot_view(c, x, put=0):
        pic = a.item_pic(x["data"]) or {}
        return {"id": x["id"], "n": x["name"], "i": pic.get("i") or "", "s": pic.get("s") or "", "pts": units(c, x["pts"]), "have": x["qty"], "put": put,
                "left": R.left_text(x["left"]) if x["food"]["days"] and c.rules["rot"] else "не портится", "fresh": R.fresh5(x["food"], x["left"]),
                "bad": R.spoiled(x["left"]), "q": x["q"] if c.rules["quality"] else 0}

    def may_see(t, admin, uid):
        return admin or t["owner"] == uid or t["key"] == "all"

    def table_view(c, t, admin, uid):
        m = calc(c, t)
        total = m["day"] + m["got"]
        own = lambda x: admin or x["owner"] is None or x["owner"]["owner"] == uid      # noqa: E731
        have, cap, _ = skins(c, t)
        need = R.water_need(c.rules, c.nums, c.place["hot"]) * len(m["eat"])
        return {"key": t["key"], "who": "" if t["key"] == "all" else t["eaters"][0]["name"], "norm": units(c, m["norm"]), "day": units(c, m["day"]), "got": units(c, m["got"]),
                "total": units(c, total), "miss": units(c, max(0, m["norm"] - total)) if total < m["norm"] else "", "full": total >= m["norm"], "edited": m["edited"],
                "p": [round(m["day"] / m["norm"] * 100, 1), round(min(m["got"], m["norm"] - m["day"]) / m["norm"] * 100, 1)] if m["norm"] else [0, 0],
                "pot": [dict(lot_view(c, m["by"][i], n), pts=units(c, m["by"][i]["pts"] * n), who=m["by"][i]["owner"]["name"] if m["by"][i]["owner"] else "Общая добыча", mine=own(m["by"][i])) for i, n in m["put"].items()],
                "bag": [dict(lot_view(c, x, m["put"].get(x["id"], 0)), who=(x["owner"]["name"] if x["owner"] else "Общая добыча") if admin or x["owner"] is None or
                             sum(1 for h in t["heroes"] if h["owner"] == uid) > 1 else "") for x in sorted(m["lots"], key=R._order) if own(x)],
                "eaters": [{"key": e["key"], "name": e["name"] if admin or e.get("ch") or e["owner"] == uid else a.npc_display(e["row"]), "skip": e["skip"], "why": e["why"] if admin else "",
                            "ate": units(c, e["ate"]) if e["ate"] and (admin or e["owner"] == uid) else ""} for e in t["eaters"]],
                "water": {"have": R.gal_text(have), "cap": R.gal_text(cap), "need": R.gal_text(need), "p": 100 if have == math.inf else round(min(1, have / need) * 100) if need else 100,
                          "low": have < need} if c.wet else None}

    def payload(cid):
        """Окно «Ужин отряда» глазами смотрящего."""
        c, admin, uid = ctx_of(cid), a.is_admin(), a.current_user()["id"]
        people = seen_people(c)
        out = {"mode": c.rules["mode"], "unit": "рационов" if c.rules["mode"] == "rations" else "очков", "admin": admin, "rot": c.rules["rot"], "bad": c.rules["bad"],
               "tables": [table_view(c, t, admin, uid) for t in tables(c, people) if may_see(t, admin, uid) and any(True for _ in t["eaters"])] if c.on or c.wet else [],
               "place": {"water": c.place["water"], "hot": c.place["hot"], "counted": c.wet}}
        if admin:
            out["place"].update(name=place_text(c.place), id=c.place["id"], src=c.place["src"], own=c.place["own"])
            out["due"] = due_view(c)
        return out

    def chip(cid):
        """Плашки у часов «Отряда»: {"text", "miss", "water", "place"} или None — еда и вода не считаются."""
        c = ctx_of(cid)
        if not (c.on or c.wet) or a.is_spectator():
            return None
        admin, uid = a.is_admin(), a.current_user()["id"]
        ts = [t for t in tables(c, seen_people(c)) if t["key"] == "all" or (t["owner"] == uid and not admin) or (admin and c.rules["mode"] in ("own", "rations"))]
        out = {"on": c.on, "wet": c.wet, "water": c.place["water"], "hot": c.place["hot"], "place": place_text(c.place) if admin else "", "text": "", "miss": False,
               "due": bool(admin and c.st["due"].get("rows"))}
        if ts and c.on:
            ms = [calc(c, t) for t in ts]
            if len(ts) == 1 or not admin:
                out["text"], out["miss"] = f"{units(c, ms[0]['day'] + ms[0]['got'])} из {units(c, ms[0]['norm'])}", ms[0]["day"] + ms[0]["got"] < ms[0]["norm"]
            else:                           # каждый сам: Мастеру — у скольких столов еды хватает
                ok = sum(1 for m in ms if m["day"] + m["got"] >= m["norm"])
                out["text"], out["miss"] = f"хватает {ok} из {len(ms)}", ok < len(ms)
        return out if ts else None

    def due_of(cid):
        """Мастеру: «Отряд недоел» — для полосы на «Отряде» и страницы «На решение»."""
        return due_view(ctx_of(cid)) if a.is_admin() else None

    def card(ch):
        """Карточка «Еда и вода» героя (templates/_food.html): игроку героя и Мастеру."""
        if ch.get("masked") or not a.sees_all(ch) or ch["status"] != "alive":
            return None
        c = ctx_of(ch["campaign_id"])
        if not (c.on or c.wet):
            return None
        people = seen_people(c)
        e = next((p for p in people if p["key"] == f"pc:{ch['id']}"), None)
        if e is None:
            return None
        lots, groups = bag(c, e), {}
        for x in sorted(lots, key=lambda x: (x["left"] is None, x["left"] or 0)):
            groups.setdefault((x["name"], x["pts"]), []).append(x)
        good = [x for x in lots if not R.spoiled(x["left"])]
        have, cap, _ = skins(c, {"heroes": [e], "loot": False})
        pts, need = sum(x["pts"] * x["qty"] for x in good), max(1, c.norm)
        return {"mode": c.rules["mode"], "on": c.on, "unit": portions(pts / R.NORM) if c.rules["mode"] == "rations" else "", "skip": e["skip"], "why": e["why"],
                "ate": units(c, min(e["ate"], 999)), "norm": units(c, c.norm), "pct": min(100, round(e["ate"] / need * 100)), "off": e["off"], "off_text": R.days_text(e["off"]),
                "lim": e["lim"], "ticks": [1 if i + 1 <= e["off"] else .5 if i + .5 <= e["off"] else 0 for i in range(e["lim"])], "sick": bool((a.load_char_state(ch["id"]).get("food") or {}).get("sick")),
                "pts": units(c, pts), "days": R.days_text(math.floor(pts / need * 2) / 2) if pts >= need / 2 else "", "clean": a.is_admin() or purifier(people),
                "rows": [{"name": n, "pts": units(c, p), "data": xs[0]["data"], "q": xs[0]["q"] if c.rules["quality"] else 0,
                          "qty": sum(x["qty"] for x in xs), "lots": [lot_view(c, x) for x in xs], "eat": next((x["id"] for x in xs if not R.spoiled(x["left"])), xs[0]["id"])}
                         for (n, p), xs in groups.items()],
                "others": [{"key": p["key"], "name": p["name"]} for p in people if p.get("ch") and p["key"] != e["key"] and (not p["secret"] or a.is_admin())],
                "bad": c.rules["bad"], "url": url_for("food_do", cid=ch["campaign_id"]),
                "water": {"have": R.gal_text(have), "cap": R.gal_text(cap), "p": 100 if have == math.inf else round(have / cap * 100) if cap else 0, "near": c.place["water"]}
                if c.wet and (not c.place["water"] or c.rules["water"] == "day") else None}

    # ------------------------------------------------------------------ действия
    def need_campaign(cid):
        a.get_campaign(cid)
        if a.is_spectator() or not a.can_see_campaign(cid):
            abort(403)

    @app.route("/campaign/<int:cid>/food.json")
    @a.login_required
    def food_json(cid):
        need_campaign(cid)
        return jsonify(payload(cid))

    def put_in(c, people, key, ident, n):
        """Сколько штук партии в котле. Убавить может любой, добавить — из своей сумки и общей добычи."""
        t = next((t for t in tables(c, people) if t["key"] == key), None)
        uid, admin = a.current_user()["id"], a.is_admin()
        if t is None or not may_see(t, admin, uid):
            abort(403)
        m = calc(c, t)
        x = m["by"].get(ident)
        if x is None:
            raise Stop("Этой еды уже нет.")
        n = max(0, min(x["qty"], n))
        if n > m["put"].get(ident, 0):
            if not (admin or x["owner"] is None or x["owner"]["owner"] == uid):
                abort(403)
            if R.spoiled(x["left"]) and c.rules["bad"] == "no":
                raise Stop("Испорченное есть нельзя.")
        c.st["pot"][key] = {k: v for k, v in {**m["put"], ident: n}.items() if v}
        save(c.cid, c.st)

    def top_up(c, people, key):
        """«Собрать до полной»: сайт докладывает недостающее."""
        t = next((t for t in tables(c, people) if t["key"] == key), None)
        if t is None or not may_see(t, a.is_admin(), a.current_user()["id"]):
            abort(403)
        m = calc(c, t)
        put = R.auto_pot(m["lots"], m["need"], m["put"] if m["edited"] else None)
        got = sum(m["by"][i]["pts"] * n for i, n in put.items())
        if put == R.auto_pot(m["lots"], m["need"]):
            c.st["pot"].pop(key, None)
        else:
            c.st["pot"][key] = put
        save(c.cid, c.st)
        return "" if got >= m["need"] else "Еды в сумках больше нет."

    def gm_do(c, act, f):
        """Действия Мастера: место, вода, кто ест, последствия."""
        old = c.st["place"] if isinstance(c.st.get("place"), dict) and c.st["place"].get("key") == c.place["key"] else {"key": c.place["key"]}
        if act == "place":
            ident = f.get("id") or ""
            c.st["place"] = {"key": c.place["key"], "id": ident} if ident in R.PLACE else None
        elif act in ("water", "hot"):
            c.st["place"] = dict(old, **{act: not c.place[act]})
        elif act == "skip":
            e = next((e for e in eaters(c) if e["key"] == f.get("key")), None)
            if e is None:
                abort(404)
            want = not e["skip"]
            if want == bool(e["why"]):
                c.st["skip"].pop(e["key"], None)
            else:
                c.st["skip"][e["key"]] = want
        elif act == "settle":
            dice = {k[4:]: int(v) for k, v in f.items() if k.startswith("d20:") and v.strip().isdigit() and 1 <= int(v) <= 20}
            return settle(c, set(f.getlist("forgive")), dice)
        elif act == "forgive":
            return settle(c, set(c.st["due"].get("rows") or {}), {})
        c.place = where(c)
        touch_here(c, c.now)
        save(c.cid, c.st)
        return ""

    @app.route("/campaign/<int:cid>/food", methods=["POST"])
    @a.login_required
    def food_do(cid):
        need_campaign(cid)
        f, act, message = request.form, request.form.get("act") or "", ""
        c = ctx_of(cid)
        if not (c.on or c.wet):
            abort(404)
        n = f.get("n", type=int) or 0
        try:
            if act in ("place", "water", "hot", "skip", "settle", "forgive"):
                if not a.is_admin():
                    abort(403)
                message = gm_do(c, act, f)
            elif act == "refill":
                if not (a.is_admin() or c.place["water"]):
                    raise Stop("Рядом нет воды.")
                for t in tables(c):
                    if may_see(t, a.is_admin(), a.current_user()["id"]):
                        c_, _, rows = skins(c, t)
                        fill_skins(rows)
                message = "Вода набрана."
            else:
                people = eaters(c)
                if act == "put":
                    put_in(c, people, f.get("t") or "all", f.get("id") or "", n)
                elif act == "fill":
                    message = top_up(c, people, f.get("t") or "all")
                elif act == "eat":
                    message = eat(c, people, f.get("id") or "", f.get("who"))
                elif act == "drop":
                    message = drop(c, people, f.get("id") or "")
                elif act == "give":
                    message = give(c, people, f.get("id") or "", f.get("to"), n)
                elif act == "purify":
                    message = purify(c, people, f.get("id") or "")
                else:
                    abort(400)
        except Stop as e:
            get_db().rollback()
            return jsonify(ok=False, error=str(e), food=payload(cid)), 409
        a.bump(cid)
        get_db().commit()
        return jsonify(ok=True, message=message, food=payload(cid))

    def strips(cid):
        """Полоса Мастеру на «Отряде»: последствия ждут решения."""
        v = due_view(ctx_of(cid))
        if v is None:
            return []
        title = "Отряд недоел" if v["food"] else "Отряду не хватило воды"
        return [{"icon": "food", "title": title, "text": ", ".join(r["name"] for r in v["rows"]), "acts": [{"label": "Решить", "dialog": "food-due-dlg", "main": True}]}]

    a.AFF_STRIPS.append(strips)
    a.food_ctx, a.food_eaters, a.food_feed, a.food_payload, a.food_chip, a.food_lacks = ctx_of, eaters, feed, payload, chip, \
        lambda cid: bool((load(cid)["due"]).get("rows"))
    a.food_units, a.food_private, a.food_skins, a.food_tables, a.food_calc, a.food_due = units, private, skins, tables, calc, due_of
    app.jinja_env.globals.update(food_card=card, food_chip=chip, food_due=due_of, food_places=R.PLACES, food_quality=R.QUALITY, food_form=form_view,
                                 food_on=lambda cid: ctx_of(cid).on, food_date=lambda cid, t: wcal.date_text(t, a.cal_cfg(cid), year=False))
