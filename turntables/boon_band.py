"""«Воины Валгаллы»: отряд, который зовёт «Благословение Валгаллы» (turntables/boons_data.py). Ходит ими игрок героя.

- Призвал в окне «Действие» — пришли 2к4 + 2 берсерка: число бросил сайт или вписал игрок. Общая сцена — static/valhalla.js.
- Бой идёт — встают в очередь одним отрядом: одна инициатива, один ход, у каждого свои хиты. В списке боя они одной строкой.
- «Удар отряда»: одна цель, один щелчок, сайт бросает за каждого. Свои кости — вписать, сколько попало и урон.
- На поле встают рядом с героем; переставить фишки можно один раз не в свой ход.
- Уходят сами: 0 хитов — воин тает, прошёл час мира — уходят все. Вне боя ждут на листе и вступают в следующий бой.

Отряд — строка boon_bands: сколько пришло, хиты тех, кто цел, до какого часа. «Жив ли отряд» нигде не записано: выводится
из часов мира, дара и строк боя. Пока идёт бой, хиты живут у участников (combatants.extra: band), после боя — в строке отряда.

Подключение: install(app_module) после turntables/boss_more.py: оборачивает combat_state, step_turn, restore_snapshot.
"""
import json
import random
import re

from flask import abort, g, request, url_for

from turntables import boss_more, combat_rules as CR, marks as M

WHO, ONE, REF, HOUR = "Воины Валгаллы", "Воин Валгаллы", "berserker", 60
LOW, HIGH = 4, 10            # 2к4 + 2
NEAR = 5                     # футов до цели: топором дальше не достать
HELPLESS = {"incapacitated", "stunned", "paralyzed", "unconscious", "petrified"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS boon_bands (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    boon_id      INTEGER NOT NULL,
    n            INTEGER NOT NULL,
    hps          TEXT NOT NULL DEFAULT '[]',
    until        INTEGER,
    ended        INTEGER NOT NULL DEFAULT 0,
    fell         INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS boon_bands_who ON boon_bands(character_id, ended);
"""


def extra_of(r):
    try:
        return json.loads(r["extra"] or "{}") if r is not None and "extra" in r.keys() and r["extra"] else {}
    except (TypeError, ValueError):
        return {}


def band_of(r):
    """Номер отряда у строки участника; 0 — сам по себе."""
    return extra_of(r).get("band") or 0


def name_of(r):
    """«Воины Валгаллы (Торин)» — общее имя отряда у строки участника; пусто — не отряд."""
    ex = extra_of(r)
    return f"{WHO} ({ex.get('owner_name', '')})" if ex.get("band") else ""


def fill(order, group, down):
    """Чей-то ход вместе с воинами отряда: ходят все, кто цел. down(строка) — повержен ли."""
    bands = {band_of(r) for r in group} - {0}
    if not bands:
        return group
    have = {r["id"] for r in group}
    return [r for r in order if (r["id"] in have or band_of(r) in bands) and not (band_of(r) and down(r))] or group


def dice(expr, twice=False):
    """Бросок «1к12+3». twice — крит: кости дважды, прибавка один раз."""
    total = sum(random.randint(1, int(s)) for n, s in CR.DICE_RX.findall(expr or "") for _ in range(int(n or 1) * (2 if twice else 1)))
    return total + sum(CR.to_int(re.sub(r"\s", "", x).replace("−", "-"), 0) for x in re.findall(r"[+−-]\s*\d+", CR.DICE_RX.sub("", expr or "")))


def shares(total, n):
    """Урон, вписанный одним числом, — поровну на попадания: концентрацию проверяют от удара, а не от суммы."""
    return [total // n + (1 if i < total % n else 0) for i in range(n)]


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("boon_bands",)          # что умеет возвращать «Отменить»
    down = lambda r: a.defeated_info(r) is not None  # noqa: E731

    # ---------------------------------------------------------------- отряд
    def fight(cid):
        return get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()

    def rows_of(cb, bid):
        """Воины отряда в этом бою, по порядку."""
        return [r for r in a.combat_order(cb["id"]) if band_of(r) == bid] if cb else []

    def label(name):
        return f"{WHO} ({name})"

    def view(r, cb):
        """Строка отряда со всем, что о нём известно сейчас."""
        b = dict(r)
        b["rows"] = rows_of(cb, b["id"])
        fell = cb is not None and b["fell"] == cb["id"] and not b["rows"]
        hps = [r["hp"] if r["hp"] is not None else r["hp_max"] or berserker()["hp"] for r in b["rows"]] if b["rows"] else [] if fell else json.loads(b["hps"] or "[]")
        b["left"] = [h for h in hps if h > 0]
        b["over"] = b["until"] is not None and b["wt"] is not None and b["wt"] >= b["until"]
        b["off"] = bool(b["ended"] or b["over"] or b["status"] != "given")          # ушли все: отпустили, прошёл час, дар забрали
        b["on"], b["name"] = not b["off"] and bool(b["left"]), label(b["hname"])
        return b

    SQL = ("SELECT b.*, h.name AS hname, h.owner_id, h.campaign_id AS home, c.world_time AS wt, COALESCE(o.status, '') AS status FROM boon_bands b"
           " JOIN characters h ON h.id = b.character_id JOIN campaigns c ON c.id = b.campaign_id LEFT JOIN boons o ON o.id = b.boon_id WHERE ")

    def bands(cid, hero=None):
        """Отряды кампании, которые ещё здесь."""
        cb = fight(cid)
        got = get_db().execute(SQL + "b.campaign_id = ? AND NOT b.ended AND h.campaign_id = b.campaign_id" + (" AND b.character_id = ?" if hero else "") + " ORDER BY b.id",
                               (cid, hero) if hero else (cid,)).fetchall()
        return [b for b in (view(r, cb) for r in got) if b["on"]]

    def one(bid):
        r = get_db().execute(SQL + "b.id = ?", (bid,)).fetchone()
        return view(r, fight(r["campaign_id"])) if r else None

    def berserker():
        return a.bestiary.SRD_BY_ID[REF]

    def snap_of(cid):
        """Снимок этого запроса: до первой правки боя."""
        s = g.get("snap_last") or a.Snapshot()
        return s.combat(cid)

    # ---------------------------------------------------------------- ход остаётся у того, у кого был
    def same_turn(cb_id, work):
        db = get_db()
        cb, order = db.execute("SELECT turn FROM combats WHERE id = ?", (cb_id,)).fetchone(), a.combat_order(cb_id)
        cur = order[min(cb["turn"], len(order) - 1)] if order else None
        work()
        if cur is None or cur["initiative"] is None:          # инициативу ещё бросают: первым станет первый
            return
        new = a.combat_order(cb_id)
        at = next((i for i, r in enumerate(new) if r["id"] == cur["id"]), None)
        if at is None and band_of(cur):          # ходивший воин пал: ход у остальных
            at = next((i for i, r in enumerate(new) if band_of(r) == band_of(cur) and not down(r)), None)
        at = min(cb["turn"], max(0, len(new) - 1)) if at is None else at
        if at != cb["turn"]:
            db.execute("UPDATE combats SET turn = ? WHERE id = ?", (at, cb_id))

    # ---------------------------------------------------------------- в бой, из боя
    def enter(cid, cb, b):
        """Отряд встаёт в очередь: одна инициатива на всех. → инициатива или None, если хозяина в бою нет."""
        db = get_db()
        if b["rows"] or not b["left"] or not db.execute("SELECT 1 FROM combatants WHERE combat_id = ? AND kind = 'pc' AND ref_id = ?", (cb["id"], b["character_id"])).fetchone():
            return None
        mon = berserker()
        ini = random.randint(1, 20) + a.dnd_data.mod((mon.get("ab") or [10] * 6)[1])
        pos = (db.execute("SELECT MAX(position) FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()[0] or 0) + 1
        ex = json.dumps({"owner": f"pc:{b['character_id']}", "owner_name": b["hname"], "comp": "valhalla", "band": b["id"]}, ensure_ascii=False)

        def work():
            for i, hp in enumerate(b["left"]):
                db.execute("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, monster, ac, extra, state) VALUES (?, 'enemy', ?, ?, ?, ?, ?, ?, ?, ?, '{}')",
                           (cb["id"], f"{ONE} {i + 1} (спутник {b['hname']})", ini, hp, mon["hp"], pos + i, f"srd:{REF}", mon["ac"], ex))
        same_turn(cb["id"], work)
        db.execute("UPDATE boon_bands SET fell = 0 WHERE id = ?", (b["id"],))
        place(cb, b["id"], b["character_id"])
        return ini

    def quit_fight(cid, cb, b):
        """Все воины отряда выходят из боя, хиты целых — обратно в строку отряда."""
        if not b["rows"]:
            return
        get_db().execute("UPDATE boon_bands SET hps = ? WHERE id = ?", (json.dumps(b["left"]), b["id"]))
        same_turn(cb["id"], lambda: get_db().executemany("DELETE FROM combatants WHERE id = ?", [(r["id"],) for r in b["rows"]]))
        for r in b["rows"]:
            a.vtt_drop_actor(f"en:{r['id']}")

    def place(cb, bid, hero):
        """Фишки воинов — на свободных клетках вокруг фишки героя. Переставить их один раз можно и не в свой ход."""
        db = get_db()
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (cb["map_id"],)).fetchone() if cb["map_id"] else None
        toks = db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (m["id"],)).fetchall() if m else []
        lead, have = next((t for t in toks if t["actor"] == f"pc:{hero}"), None), {t["actor"] for t in toks}
        ids = [r["id"] for r in rows_of(cb, bid) if f"en:{r['id']}" not in have]
        if lead is None or not ids:
            return
        at = boss_more.spots(m, lead, [(t["x"], t["y"], boss_more.CELLS.get(t["size"], 1)) for t in toks], 1, len(ids))
        if len(at) < len(ids):
            return
        a.vtt_place(m, None, [("cb", i, 1) for i in ids], lead["x"], lead["y"], hidden=bool(lead["hidden"]), at=at)
        for i in ids:
            t = db.execute("SELECT id, data FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], f"en:{i}")).fetchone()
            if t:
                db.execute("UPDATE vtt_tokens SET side = 'ally', data = ? WHERE id = ?", (json.dumps(dict(json.loads(t["data"] or "{}"), allow_once=1), ensure_ascii=False), t["id"]))

    def summon(akey, boon_id, form):
        """Призыв из окна «Действие» (subclass_mech.apply). → строка в журнал."""
        cid, db = (request.view_args or {}).get("cid"), get_db()
        ch = a.get_character(int(akey[3:]))
        cb, snap = fight(cid), snap_of(cid)
        n = CR.to_int(form.get("mech_roll"), 0) or random.randint(1, 4) + random.randint(1, 4) + 2
        wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        bid = db.execute("INSERT INTO boon_bands (campaign_id, character_id, boon_id, n, hps, until, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (cid, ch["id"], boon_id, n, json.dumps([berserker()["hp"]] * n), None if wt is None else wt + HOUR, a.now())).lastrowid
        snap.items.append({"k": f"row:boon_bands:{bid}", "v": None})          # до призыва отряда не было
        ini = enter(cid, cb, one(bid)) if cb else None
        a.fx_event(cid, "valhalla", who=ch["name"], n=n, o=ch["owner_id"])
        return f"{ch['name']}: пришли воины Валгаллы, {n}" + (f". Инициатива {ini}" if ini is not None else ". Вступят в бой вместе с хозяином" if not cb else "")

    a.boon_summon = summon

    # ---------------------------------------------------------------- сами уходят
    prev_cleanup = a.companions_cleanup

    def cleanup(cid, cb, notes):
        """К спутникам, которые исчезают сами: павший воин тает, а после часа уходят все."""
        prev_cleanup(cid, cb, notes)
        for bid in dict.fromkeys(band_of(r) for r in a.combat_order(cb["id"]) if band_of(r)):
            b = one(bid)
            if b is None or b["off"]:
                if b is None:
                    rows = rows_of(cb, bid)
                    same_turn(cb["id"], lambda: get_db().executemany("DELETE FROM combatants WHERE id = ?", [(r["id"],) for r in rows]))
                    continue
                quit_fight(cid, cb, b)
                notes.append(f"{b['name']}: ушли" + (", час прошёл" if b["over"] else ""))
                continue
            fell = [r for r in b["rows"] if r["hp"] is not None and r["hp"] <= 0]
            if fell:
                same_turn(cb["id"], lambda: get_db().executemany("DELETE FROM combatants WHERE id = ?", [(r["id"],) for r in fell]))
                for r in fell:
                    a.vtt_pal_gone(cid, f"en:{r['id']}")
                if not b["left"]:
                    get_db().execute("UPDATE boon_bands SET fell = ? WHERE id = ?", (cb["id"], bid))
                notes.append(f"{b['name']}: " + ("пал последний" if not b["left"] else f"пали {len(fell)}, целы {len(b['left'])}" if len(fell) > 1 else f"пал один, целы {len(b['left'])}"))
        return notes

    a.companions_cleanup = cleanup

    prev_moved, prev_passed = a.world_time_moved, a.clock_passed

    def hour(cid, old, new):
        """Час прошёл вне боя — строка в журнале. В бою об этом скажет cleanup."""
        if old is None or new is None or (cid, old, new) in g.setdefault("band_clock", set()):
            return
        g.band_clock.add((cid, old, new))
        cb = fight(cid)
        for r in get_db().execute(SQL + "b.campaign_id = ? AND NOT b.ended AND b.until > ? AND b.until <= ?", (cid, old, new)).fetchall():
            b = view(r, cb)
            if b["left"] and not b["rows"] and b["status"] == "given":
                a.log_event(cid, f"{b['name']}: ушли, час прошёл", "boon")

    def moved(cid, old, new):
        hour(cid, old, new)
        return prev_moved(cid, old, new)

    def passed(cid, old, new):
        hour(cid, old, new)
        return prev_passed(cid, old, new)

    a.world_time_moved, a.clock_passed = moved, passed

    prev_finish = a.finish_combat_report

    def finish_combat_report(cid, cb):
        """Бой кончился: хиты целых воинов запоминает отряд, фишки уходят с поля."""
        db = get_db()
        for bid in {band_of(r) for r in a.combat_order(cb["id"])} - {0} | {r[0] for r in db.execute("SELECT id FROM boon_bands WHERE fell = ?", (cb["id"],))}:
            b = one(bid)
            if b is None:
                continue
            if g.get("snap_last") is not None:
                g.snap_last.row("boon_bands", bid)
            db.execute("UPDATE boon_bands SET hps = ?, fell = 0 WHERE id = ?", (json.dumps(b["left"]), bid))
            for r in b["rows"]:
                a.vtt_drop_actor(f"en:{r['id']}")
        return prev_finish(cid, cb)

    a.finish_combat_report = finish_combat_report

    prev_join = a.pal_join

    def pal_join(cid, cb_id, *more, **kw):
        """Начался бой или вступил герой: отряд, который его ждал, встаёт рядом."""
        out = prev_join(cid, cb_id, *more, **kw)
        band_join(cid)
        return out

    def band_join(cid, turn=0):
        """Отряды, чьи герои уже в бою, встают рядом. → чей теперь ход: очередь могла сдвинуться."""
        cb = fight(cid)
        for b in bands(cid) if cb else ():
            if not b["rows"]:
                if g.get("snap_last") is not None:
                    g.snap_last.row("boon_bands", b["id"])
                enter(cid, cb, b)
        cb = fight(cid)
        return cb["turn"] if cb else turn

    a.pal_join, a.band_join = pal_join, band_join

    restore_was = a.restore_snapshot

    def restore_snapshot(dump, *more, **kw):
        """Отменили призыв — фишки воинов уходят вместе с ним; вернули — встают снова."""
        def now():
            return {r["id"]: (r["combat_id"], band_of(r)) for r in get_db().execute("SELECT id, combat_id, extra FROM combatants WHERE extra LIKE '%\"band\"%'")}
        was = now()
        out = restore_was(dump, *more, **kw)
        have = now()
        for i in set(was) - set(have):
            a.vtt_drop_actor(f"en:{i}")
        for cb_id, bid in {have[i] for i in set(have) - set(was)}:
            b, cb = one(bid), get_db().execute("SELECT * FROM combats WHERE id = ?", (cb_id,)).fetchone()
            if b and cb:
                place(cb, bid, b["character_id"])
        return out

    a.restore_snapshot = restore_snapshot

    # ---------------------------------------------------------------- очередь ходов
    prev_step, prev_pass = a.step_turn, a.pass_turn_if_defeated

    def first_of(order, bid):
        return next((i for i, r in enumerate(order) if band_of(r) == bid and not down(r)), None)

    def step_turn(order, turn, rnd, step, on_new_round):
        """«Предыдущий ход» перешагивает отряд целиком и встаёт на первого целого воина."""
        was = band_of(order[turn]) if 0 <= turn < len(order) else 0
        turn, rnd = prev_step(order, turn, rnd, step, on_new_round)
        for _ in order if step < 0 and was else ():
            if band_of(order[turn]) != was:
                break
            turn, rnd = prev_step(order, turn, rnd, step, on_new_round)
        at = first_of(order, band_of(order[turn])) if step < 0 and band_of(order[turn]) else None
        return (turn if at is None else at), rnd

    def pass_turn_if_defeated(cid, snap, pc_notes, gm_notes):
        """Пал воин, на котором стоял ход: ход остаётся у отряда, пока цел хоть один."""
        cb = fight(cid)
        order = a.combat_order(cb["id"]) if cb else []
        cur = order[min(cb["turn"], len(order) - 1)] if order else None
        if cur is not None and band_of(cur) and down(cur) and first_of(order, band_of(cur)) is not None:
            get_db().execute("UPDATE combats SET turn = ? WHERE id = ?", (first_of(order, band_of(cur)), cb["id"]))
            return None
        return prev_pass(cid, snap, pc_notes, gm_notes)

    a.step_turn, a.pass_turn_if_defeated = step_turn, pass_turn_if_defeated

    # ---------------------------------------------------------------- как видно в списке боя
    prev_entry = a.companion_entry_hook

    def entry(cid, item, row, cb):
        prev_entry(cid, item, row, cb)
        ex = extra_of(row)
        if ex.get("band"):          # свои: хиты и КД видит весь стол
            item.update(band=ex["band"], band_name=label(ex.get("owner_name", "")), hp_visible=True, ac_pub=None if a.is_admin() else row["ac"])

    a.companion_entry_hook = entry

    prev_state = a.combat_state

    def combat_state(cid):
        """Отряд — одна строка списка: у первого воина band_head, у остальных только номер отряда."""
        cs = prev_state(cid)
        if not cs or not any(e.get("band") for e in cs["entries"]):
            return cs
        seen, places = {}, []
        for e in cs["entries"]:
            bid = e.get("band")
            if bid not in seen or not bid:
                places.append(e)
            if bid:
                seen.setdefault(bid, []).append(e)
        for bid, lst in seen.items():
            r = get_db().execute("SELECT n FROM boon_bands WHERE id = ?", (bid,)).fetchone()
            live = [e for e in lst if not e.get("fallen")]
            n = max(r["n"] if r else 0, len(lst))
            hits = [e["hit"] for e in lst if e.get("hit")]
            lst[0]["band_head"] = {
                "id": bid, "hp": sum(max(0, e["hp"] or 0) for e in live), "hp_max": n * (lst[0]["hp_max"] or 1),
                "hit": dict(max(hits, key=lambda h: h["n"]), n=sum(h["n"] for h in hits)) if hits else None, "name": lst[0]["band_name"], "who": WHO, "owner": lst[0].get("owner_name", ""), "n": n, "left": len(live), "ini": lst[0]["initiative"], "ac": lst[0].get("ac") or lst[0].get("ac_pub"),
                "bars": [max(1, round(100 * (e["hp"] or 0) / (e["hp_max"] or 1))) for e in live] + [0] * (n - len(live)), "now": any(e.get("now") for e in live),
                "done": all(e.get("turn_done") for e in live), "acted": sum(1 for e in live if (e.get("econ") or {}).get("action")), "can_act": lst[0]["can_act"], "mine": lst[0].get("mine"),
                "cb": live[0]["id"] if live else lst[0]["id"], "url": url_for("band_strike", bid=bid)}
        cur = cs["current"]
        cs["total"] = len(places)
        cs["place"] = next((i for i, e in enumerate(places, 1) if e is cur or cur and cur.get("band") and e.get("band") == cur["band"]), 1)
        cs["acting_names"] = list(dict.fromkeys(e.get("band_name") or e["name"] for e in cs["acting"]))
        return cs

    a.combat_state = combat_state

    def faces(entries):
        """Отряд — одной строкой: порядок ходов в сцене «Бой!», телевизор."""
        out, seen = [], set()
        for e in entries:
            if not e.get("band"):
                out.append(e)
            elif e["band"] not in seen:
                seen.add(e["band"])
                out.append(dict(e, name=e["band_name"], fallen=not (e.get("band_head") or {}).get("left", 1)))
        return out

    prev_tv = a.tv_combat

    def tv_combat(cid):
        """Телевизор: отряд одной строкой с делениями — по одному на воина."""
        out = prev_tv(cid)
        cs = a.combat_state(cid) if out else None
        heads = {e["id"]: e["band_head"] for e in cs["entries"] if e.get("band_head")} if cs else {}
        if not heads:
            return out
        band, rows = {e["id"]: e.get("band") for e in cs["entries"]}, []
        for r in out["rows"]:
            h = heads.get(r["id"])
            if h:
                rows.append(dict(r, id=f"band-{h['id']}", name=h["name"], band=h, current=h["now"], hp=h["hp"], hp_max=h["hp_max"], hit=h["hit"], conds=[], marks=[], exhaustion=0, temp=0,
                                 conc=None, roll=None, dodge=False, fallen=not h["left"], final=None, knocked=False))
            elif not band.get(r["id"]):
                rows.append(r)
        cur = next((r for r in rows if r["current"]), None)
        return dict(out, rows=rows, current=cur if cur and cur["initiative"] is not None else None, acting=[r for r in rows if r["current"] and r["initiative"] is not None])

    def strip(order, cur):
        """Полоса ходов на поле: одна плашка на отряд — у того, чей ход, или у первого целого."""
        out, bands_ = [], {}
        for o in order:
            r = get_db().execute("SELECT * FROM combatants WHERE id = ?", (o["cb"],)).fetchone() if o["kind"] == "enemy" and o.get("of") else None
            bid = band_of(r)
            if not bid:
                out.append(o)
                continue
            if bid not in bands_:
                bands_[bid] = dict(o, name=WHO, many=0)
                out.append(bands_[bid])
            b = bands_[bid]
            b["many"] += not o["fallen"]
            if b["fallen"] and not o["fallen"] or cur and cur["id"] == o["cb"]:
                b.update(key=o["key"], cb=o["cb"], fallen=o["fallen"])
        return out

    def band_names(group, me):
        """С кем вместе ходит me: имена без повторов, свой отряд не в счёт."""
        own = me.get("band_name") or me["name"]
        return [x for x in dict.fromkeys(e.get("band_name") or e["name"] for e in group if e is not me) if x != own]

    a.band_faces, a.tv_combat, a.band_strip, a.band_names = faces, tv_combat, strip, band_names

    prev_info, prev_side = a.combatant_info, a.key_side

    def combatant_info(db, row):
        """В итогах боя воины — на стороне отряда, а не врагов."""
        name, side, key = prev_info(db, row)
        return (name_of(row) or name, "party" if band_of(row) else side, key)

    def key_side(key):
        r = get_db().execute("SELECT extra FROM combatants WHERE id = ?", (key[3:],)).fetchone() if key.startswith("en:") and key[3:].isdigit() else None
        return "party" if band_of(r) else prev_side(key)

    a.combatant_info, a.key_side = combatant_info, key_side

    # ---------------------------------------------------------------- «Удар отряда»
    def axe(cid, row):
        """Топор берсерка: первая рукопашная атака статблока."""
        return next((s for s in a.attack_sources(f"en:{row['id']}", cid) if s["melee"]), None)

    def ready_of(cid, b, tkey=""):
        """Кто ещё не бил в этот ход и может: [(строка, футов до цели или None)], ближние первыми."""
        out = []
        for r in b["rows"]:
            conds = {c.get("key") for c in json.loads(r["state"] or "{}").get("conditions") or []}
            if (r["hp"] or 0) > 0 and not down(r) and not json.loads(r["econ"] or "{}").get("action") and not conds & HELPLESS:
                out.append((r, a.vtt_pair_ft(cid, f"en:{r['id']}", tkey) if tkey else None))
        return sorted(out, key=lambda x: (x[1] is None, x[1] or 0))

    def allowed(bid):
        b = one(bid) or abort(404)
        c = a.get_campaign(b["campaign_id"])
        if not a.can_act_char(a.get_character(b["character_id"]), c):
            abort(403)
        return b, c

    def foes(cid, b):
        """Кого бить: враги первыми, потом остальные; только те, кого видит сам игрок."""
        out = []
        for e in (a.combat_state(cid) or {"entries": []})["entries"]:
            if not e.get("fallen") and not e.get("lair") and e.get("band") != b["id"]:
                out.append({"key": e["akey"], "name": e["name"], "foe": int(e["kind"] == "enemy" and not e.get("owner_name"))})
        return sorted(out, key=lambda t: -t["foe"])

    def their_turn(cb, b):
        order = a.combat_order(cb["id"])
        return bool(order) and b["id"] in {band_of(r) for r in a.turn_group_at(b["campaign_id"], order, cb["turn"])}

    @app.get("/band/<int:bid>/strike")
    @a.login_required
    def band_strike(bid):
        """Для окна «Удар отряда»: цели и сколько воинов до каждой достают."""
        b, _c = allowed(bid)
        cid, cb = b["campaign_id"], fight(b["campaign_id"])
        if not cb or not b["rows"]:
            return {"ok": False, "error": "Воины сейчас не в бою."}, 409
        ready, src, seen = ready_of(cid, b), axe(cid, b["rows"][0]), foes(cid, b)
        for t in seen:
            ft = [a.vtt_pair_ft(cid, f"en:{r['id']}", t["key"]) for r, _ in ready]
            t["near"] = sum(1 for f in ft if f is not None and f <= NEAR) if any(f is not None for f in ft) else None
        return {"ok": True, "name": b["name"], "ready": len(ready), "left": len(b["left"]), "n": b["n"], "targets": seen, "turn": their_turn(cb, b),
                "say": f"{src['name']}: {CR.fmt(src['bonus'])}, {src['dmg']} {src['dtype']}" if src else "", "cb": b["rows"][0]["id"], "end": url_for("turn_end", cid=cid)}

    @app.post("/band/<int:bid>/strike")
    @a.login_required
    def band_strike_do(bid):
        """Удар: сайт бросает за каждого или игрок вписал, сколько попало и урон. Цель упала — остальные не бьют."""
        b, _c = allowed(bid)
        f, db, cid = request.form, get_db(), b["campaign_id"]
        db.execute("BEGIN IMMEDIATE")
        b, cb, tkey = one(bid), fight(cid), f.get("target", "")
        no = lambda text, code=400: ({"ok": False, "error": text}, code)  # noqa: E731
        if not cb or not b["rows"]:
            return no("Воины сейчас не в бою.", 409)
        t_say = next((t for t in foes(cid, b) if t["key"] == tkey), None)
        tgt = a.combat_creature(tkey, cid) if t_say else None
        if tgt is None:
            return no("Выберите цель.")
        ready, hand = ready_of(cid, b, tkey), f.get("mode") == "hand"
        n = min(max(1, CR.to_int(f.get("n"), len(ready))), len(ready))
        if not ready:
            return no("В этот ход все уже били.", 409)
        hits, total = CR.to_int(f.get("hits"), -1), CR.to_int(f.get("dmg"), -1)
        if hand and not 0 <= hits <= n:
            return no(f"Попало: от 0 до {n}.")
        if hand and hits and not 1 <= total <= 999:
            return no("Впишите урон.")
        if not hand and tgt["ac"] is None:
            return no("КД цели сайт не знает. Бросьте сами и впишите, сколько попало.")
        snap, reck, mode = a.Snapshot().combat(cid), f.get("reckless") == "1", a.combat_rules_of(cid)["crit"]
        st, ctx, save, _gm, t_pub, t_cb = a.subject_by_key(tkey, cid, snap)
        src, notes, rolls, applied, raw = axe(cid, ready[0][0]), [], [], 0, 0
        dt = CR.dtype_id(src["dtype"]) or "slash"
        blows = iter(shares(total, hits) if hand and hits else [])
        went = []
        for r, _ft in ready[:n]:
            if a.tracker.current_hp(st, ctx) == 0:          # цель упала: остальные ударят по другой
                break
            went.append(r)
            one_roll = {}
            if hand:
                hurt = next(blows, 0)
            else:
                s = a.attack_setup(cid, f"en:{r['id']}", tkey, src["sel"])
                why = s["reasons"] + ([CR.R("reckless", "adv", "Безрассудная атака")] if reck else [])
                adv, _say = CR.mode_of(why)
                d1, d2 = random.randint(1, 20), random.randint(1, 20)
                roll = CR.roll_attack(d1, d2, adv, s["src"]["bonus"], tgt["ac"] + (s["cover"] or 0), s["src"]["crit_from"], s["auto"])
                hurt = dice(src["dmg"], roll["crit"] and mode == "dice") if roll["hit"] else 0
                hurt = CR.crit_total(hurt, mode, CR.dice_max(re.sub(r"[+−-]\s*\d+", "", src["dmg"]))) if roll["crit"] else hurt
                one_roll = {"d": [d1] if adv == "normal" else [d1, d2], "take": roll["d"], "sum": roll["total"], "hit": roll["hit"], "crit": roll["crit"], "dmg": max(0, hurt)}
                rolls.append(one_roll)
            if hurt > 0:
                res = a.target_damage(cid, tkey, [{"n": hurt, "dt": dt, "dts": [dt], "ru": CR.DTYPE_RU.get(dt, dt)}], src["magical"])
                raw, applied = raw + hurt, applied + res["total"]
                a.tracker.mark_hit(st, *a.fx_hits.resolve(src["sel"], "attack", src["dtype"], monster_names=[src["name"]] * 9), crit=bool(one_roll.get("crit")), mod=res["mod"] or "")
                if res["total"] > 0:
                    a.tracker.apply(st, ctx, a._OpForm(op="damage", n=res["total"]), notes)
        save()
        for r in went:          # действие потрачено; безрассудным ударить легче до их следующего хода
            row = db.execute("SELECT econ, state FROM combatants WHERE id = ?", (r["id"],)).fetchone()
            rs = a.tracker.normalize(json.loads(row["state"] or "{}"))
            if reck:
                M.add(rs, "reckless", "Безрассудная атака: атаки по нему с преимуществом", src=f"en:{r['id']}", until={"who": f"cb:{r['id']}", "when": "start", "skip": 0})
            keep = {k: v for k, v in rs.items() if k != "hp"}
            db.execute("UPDATE combatants SET econ = ?, state = ? WHERE id = ?",
                       (json.dumps(dict(json.loads(row["econ"] or "{}"), action=True)), json.dumps(keep, ensure_ascii=False) if reck else row["state"], r["id"]))
        good = hits if hand else sum(1 for x in rolls if x["hit"])
        crit = any(x["crit"] for x in rolls)
        order = a.combat_order(cb["id"])
        hit = a.fx_hits.resolve(src["sel"], "attack", src["dtype"], monster_names=[src["name"]] * 9)
        a.boss_src(b["name"], "Удар отряда")
        fell = bool(t_cb and applied and a.check_defeat(db, cb, t_cb, st, ctx, applied, {"k": hit[0], "s": hit[1], "t": hit[2], "c": crit}))
        ev = a.combat_stat(cid, cb, order[min(cb["turn"], len(order) - 1)]["id"], b["name"], f"en:{went[0]['id']}", tkey, t_pub, st, ctx, "damage", applied, crit, fell, src["dtype"],
                           f"Удар отряда: попали {good} из {len(went)}") if applied else None
        text = f"{b['name']} → {t_pub}: попали {good} из {len(went)}" + (f", урон {applied}" if applied else ", урона нет" if good else "") + (". " + f"{t_pub} повержен" if fell else "")
        extra_notes = list(dict.fromkeys(x for x in notes if "урона → хиты" not in x))
        checks = [x for x in extra_notes if "концентрац" in x.lower()]
        extra_notes = [x for x in extra_notes if x not in checks[:-1]]          # один спасбросок концентрации, а не пять
        secret = tkey.startswith("en:")
        log = a.log_event(cid, [text] + ([] if secret else extra_notes), kind="combat", undo=snap.dump())
        if ev:
            db.execute("UPDATE combat_events SET log_id = ? WHERE id = ?", (log, ev))
        told = ("к20: " + ", ".join("/".join(map(str, x["d"])) + ("!" if x["crit"] else "") for x in rolls) + f"; КД {tgt['ac']}") if rolls else ""
        gm = [x for x in ([f"{b['name']}: {told}"] if told else []) + (extra_notes if secret else []) if x]
        if gm:
            a.log_event(cid, gm, kind="combat", gm_only=True)
        a.pass_turn_if_defeated(cid, snap, [], [])
        a.bump(cid)
        db.commit()
        return {"ok": True, "rolls": rolls, "hits": good, "went": len(went), "sum": applied, "raw": raw, "target": t_pub, "down": fell, "ready": len(ready) - len(went)}

    @app.post("/band/<int:bid>/act")
    @a.login_required
    def band_act(bid):
        """Кнопки отряда: join — вывести в бой, leave — отпустить."""
        b, _c = allowed(bid)
        cid, act, db = b["campaign_id"], request.form.get("act"), get_db()
        snap = a.Snapshot().combat(cid).row("boon_bands", bid)
        cb = fight(cid)
        if not b["on"]:
            return {"ok": False, "error": "Воины уже ушли."}, 409
        if act == "join":
            ini = enter(cid, cb, b) if cb else None
            if ini is None:
                return {"ok": False, "error": "Воины уже в бою." if b["rows"] else "Сначала в бой вступает герой."}, 409
            a.log_event(cid, f"{b['name']}: вступили в бой, {len(b['left'])}. Инициатива {ini}", kind="combat", undo=snap.dump())
        elif act == "leave":
            quit_fight(cid, cb, b) if cb else None
            db.execute("UPDATE boon_bands SET ended = 1 WHERE id = ?", (bid,))
            a.log_event(cid, f"{b['name']}: отпущены", kind="combat" if cb else "boon", undo=snap.dump())
        else:
            abort(400)
        a.bump(cid)
        db.commit()
        return {"ok": True}

    # ---------------------------------------------------------------- лист героя, сохранение инициативы
    def hero_bands(ch):
        """Для карточки дара на листе: сколько целы и когда уйдут."""
        cb = fight(ch["campaign_id"]) if ch["campaign_id"] else None
        inside = cb and get_db().execute("SELECT 1 FROM combatants WHERE combat_id = ? AND kind = 'pc' AND ref_id = ?", (cb["id"], ch["id"])).fetchone()
        out = []
        for b in bands(ch["campaign_id"], ch["id"]) if ch["campaign_id"] else ():
            mins = b["until"] - b["wt"] if b["until"] is not None and b["wt"] is not None else None
            mx = berserker()["hp"]
            out.append({"id": b["id"], "boon": b["boon_id"], "n": b["n"], "left": len(b["left"]), "bars": [max(1, round(100 * h / mx)) for h in b["left"]] + [0] * (b["n"] - len(b["left"])),
                        "mins": mins, "may": a.can_act_char(ch), "fight": bool(b["rows"]), "can_join": bool(inside and not b["rows"]), "url": url_for("band_act", bid=b["id"])})
        return out

    app.jinja_env.globals["boon_bands"] = hero_bands

    def save_ini(cb, form, changes):
        """Поле инициативы у строки отряда: одно на всех воинов. Пишем, только если Мастер его изменил (table_seen.py)."""
        for r in {band_of(x): x for x in a.combat_order(cb["id"]) if band_of(x)}.values():
            v = form.get(f"ini_band_{band_of(r)}")
            new = CR.to_int(v, None) if v is not None and v.strip() != form.get(f"was_band_{band_of(r)}") else r["initiative"]
            if new is not None and new != r["initiative"]:
                get_db().executemany("UPDATE combatants SET initiative = ? WHERE id = ?", [(new, x["id"]) for x in rows_of(cb, band_of(r))])
                changes.append(f"{label(extra_of(r).get('owner_name', ''))} {new}")

    a.band_ini = save_ini

    prev_panel = app.view_functions["turn_panel"]

    def turn_panel(cid):
        """«Мой ход» у воина: первой строкой — «Удар отряда», имя — отряда."""
        out, key = prev_panel(cid), request.args.get("actor", "")
        r = get_db().execute("SELECT * FROM combatants WHERE id = ?", (key[3:],)).fetchone() if key.startswith("en:") and key[3:].isdigit() else None
        b = one(band_of(r)) if isinstance(out, dict) and band_of(r) else None
        if b and b["rows"]:
            n = len(ready_of(cid, b))
            out["groups"]["action"].insert(0, {"name": "Удар отряда", "sub": f"ещё не били: {n} из {len(b['left'])}", "ok": n > 0, "why": "все уже били", "band": url_for("band_strike", bid=b["id"])})
            out.update(name=b["name"], band={"left": len(b["left"]), "ready": n})
        return out

    app.view_functions["turn_panel"] = turn_panel

    def turn_face(cs, e):
        """Кем ходит игрок в ход отряда: первым воином, который ещё не бил."""
        lst = [x for x in cs["entries"] if x.get("band") == e.get("band") and not x.get("fallen")] if e and e.get("band") else []
        return next((x for x in lst if not (x.get("econ") or {}).get("action")), lst[0] if lst else e)

    a.band_face = turn_face

    # ---------------------------------------------------------------- сцена: хозяину героя своя
    prev_fx = a.fx_rows

    def fx_rows(rows, admin, combats, tv=False, uid=None):
        out = prev_fx(rows, admin, combats, tv, uid)
        for e in out:
            if e["kind"] == "valhalla":
                o = e["data"].pop("o", None)
                if uid and o == uid and not admin and not tv:
                    e["data"]["mine"] = 1
        return out

    a.fx_rows = fx_rows
