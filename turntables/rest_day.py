"""«Что дал отдых»: своё окно игрока после отдыха.

Сверху — что вернулось: хиты, ячейки, кости хитов, умения, истощение, что закончилось. Ниже — «На сегодня»: заклинания
на день, заряды предметов, утренний спасбросок от болезни и всё, что герой выбирает заново (turntables/rest_choices.py:
фаза луны, знамение, руны, инфузии…), под ним — «Можно сменить»: выборы, которые действуют и так.
После долгого отдыха окно есть у каждого, после короткого — только у тех, кому есть что выбрать.
После простоя (turntables/downtime.py) — одно окно за все дни, вслед за его итогом.
Окно открывается само после общей сцены (static/rest-day.js). «Сделаю позже» прячет его: на «Отряде» остаётся строка
с тем, что ещё не выбрано. Мастер и телевизор видят только общую сцену.

Где хранится: rest_days, строка на героя: status open | done; data —
{"from", "to": часы мира, "back": [что вернулось], "why": [почему силы не вернулись],
 "kind": "short" у короткого отдыха, "prep": 1 | "same" («Как вчера»), "items": {id окна зарядов: сколько было},
 "picks": {строка выбора: её память — rest_choices.py},
 "days": "7 дней", "res": [итоги занятий и монеты] — после простоя,
 "roll0": последняя просьба о броске до отдыха, "later": отложено, "at": когда показать сам}.
Строки «На сегодня» считаются на ходу (todo): выбор мог случиться и в другом месте — на странице подготовки, у предмета.

Отмена отдыха убирает и окно: строка входит в снимок отмены. Подключение: install(app_module) в конце app.py.
"""
import json
import re
from datetime import datetime, timedelta

from flask import abort, g, request, url_for

from turntables import ac_effects, dnd_data as D, marks as M, multiclass as MC, tracker as T

SCHEMA = """
CREATE TABLE IF NOT EXISTS rest_days (           -- «Что дал отдых»: окно игрока после отдыха (turntables/rest_day.py)
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    rest_id      INTEGER NOT NULL REFERENCES rests(id) ON DELETE CASCADE,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    status       TEXT NOT NULL DEFAULT 'open',     -- open | done
    data         TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rest_days_open ON rest_days(status, character_id);
"""
FRESH = timedelta(hours=12)          # столько после отдыха окно открывается само; потом остаётся строка на «Отряде»
FRESH_DAYS = timedelta(days=30)       # простой доигрывают между встречами: окно ждёт, пока игрок зайдёт
RES_MAX = 5                          # столько умений — строками, остальные одной строкой «Ещё вернулось»
ENDED_MAX = 5
RES_ICONS = {"arcane_recovery": "u-spell", "natural_recovery": "u-spell", "sorcery": "u-magic", "action_surge": "u-action", "rage": "u-flame",
             "wildshape": "u-shape", "lay_on_hands": "u-hand", "channel": "u-sun", "indomitable": "u-shield", "armorer_field": "u-shield",
             "inspiration": "u-celebrate", "flash_of_genius": "u-idea", "divine_sense": "u-eye"}


def plus(n):
    return f"+{n}" if n >= 0 else f"−{-n}"


def pretty(formula):
    """«1к6+1» → «1к6 + 1»."""
    return re.sub(r"\s*([+−-])\s*", lambda m: f" {m.group(1).replace('-', '−')} ", formula or "").strip()


def ended(old, new):
    """Что закончилось за ночь: названия, как их видит хозяин героя. Чужие тайны (метки только для Мастера) сюда не попадают."""
    out = []
    if old["conc"] and not new["conc"]:
        out.append(old["conc"]["spell"])
    left = {e["key"] for e in new["ac_effects"]}
    out += [ac_effects.SPECS[e["key"]][0] for e in old["ac_effects"] if e["key"] not in left and e["key"] in ac_effects.SPECS]
    left = {c["key"] for c in new["conditions"]}
    out += [D.CONDITIONS_BY_ID[c["key"]]["name"] for c in old["conditions"] if c["key"] not in left]
    left = {m.get("id") for m in new["marks"]}
    for m in old["marks"]:
        if m.get("id") in left or not M.seen(m, "own"):
            continue
        name = re.split(r"[:;(,.]| — ", str(m.get("me") or m.get("t") or ""))[0].strip(" «»")
        if name and len(name) <= 40:
            out.append(name)
    if old["temp"] and not new["temp"]:
        out.append("Временные хиты")
    seen, res = set(), []
    for n in out:
        if n.casefold() not in seen:
            seen.add(n.casefold())
            res.append(n[:1].upper() + n[1:])
    return res


def back_rows(old, new, ctx, useless):
    """Что дал отдых: строки окна. old и new — состояние до и после, useless — отдых сил не дал (было 0 хитов)."""
    rows, gain, same = [], False, {"d": "как было", "txt": 1, "off": 1}
    top = T.max_hp(new, ctx)
    if ctx.hp_max and top:
        a, b = min(T.current_hp(old, ctx) or 0, top), min(T.current_hp(new, ctx) or 0, top)
        gain = b > a
        rows.append({"k": "hp", "a": a, "b": b, "max": top})
    if not useless:
        got = [[i + 1, n, min(n, old["slots_used"].get(str(i + 1), 0))] for i, n in enumerate(ctx.slots or [])]
        got = [x for x in got if x[2] > 0]
        if got:
            rows.append({"k": "slots", "s": got})
        if ctx.pact and min(ctx.pact[0], old["pact_used"]):
            rows.append({"i": "u-gem", "n": "Ячейки договора", "s": f"{ctx.pact[1]} круг", "d": plus(min(ctx.pact[0], old["pact_used"]))})
    if ctx.level:
        a, b = max(0, ctx.level - old["hd_used"]), max(0, ctx.level - new["hd_used"])
        if b > a:
            rows.append({"i": "u-dice", "n": "Кости хитов", "s": f"{a} → {b} из {ctx.level}", "d": plus(b - a)})
        elif useless:
            rows.append({"i": "u-dice", "n": "Кости хитов", "s": f"{b} из {ctx.level}", **same})
    was, res = {(r["key"], r["name"]): r["cur"] for r in old["resources"]}, []
    for r in new["resources"]:
        a = was.get((r["key"], r["name"]), r["cur"])
        if r["cur"] > a and r["max"] < 99:
            res.append({"i": RES_ICONS.get(r["key"], "u-swirl"), "n": r["name"], "s": f"{a} → {r['cur']}" if r["max"] > 1 else "", "d": plus(r["cur"] - a)})
    if useless and any(r["cur"] < r["max"] and r["reset"] != "none" for r in new["resources"]):
        rows.append({"i": "u-action", "n": "Умения", **same})
    if useless and (new["slots_used"] or new["pact_used"]):
        rows.append({"i": "u-gem", "n": "Ячейки", **same})
    cut = RES_MAX if len(res) > RES_MAX + 1 else len(res)
    rows += res[:cut]
    if res[cut:]:
        rows.append({"i": "u-swirl", "n": "Ещё вернулось", "s": ", ".join(r["n"] for r in res[cut:])})
    if old["exhaustion"] > new["exhaustion"]:
        rows.append({"i": "u-exhaustion", "n": "Истощение", "s": f"{old['exhaustion']} → {new['exhaustion']}", "d": plus(new["exhaustion"] - old["exhaustion"])})
    elif new["exhaustion"]:
        rows.append({"i": "u-exhaustion", "n": "Истощение", "s": str(new["exhaustion"]), **same})
    gone = ended(old, new)
    if gone:
        more = f" и ещё {len(gone) - ENDED_MAX}" if len(gone) > ENDED_MAX + 1 else ""
        rows.append({"i": "u-hourglass", "n": "Закончилось", "s": ", ".join(gone[:ENDED_MAX] if more else gone) + more, "off": 1})
    return rows, gain or any(not r.get("off") for r in rows if r.get("k") != "hp") or bool(gone)


def why_rows(old, new, ctx, hp0):
    """Почему отдых не дал сил (Книга игрока: в начале долгого отдыха нужен хотя бы 1 хит)."""
    a, b = T.current_hp(old, ctx), T.current_hp(new, ctx)
    out = ["В начале отдыха было 0 хитов. По правилам нужен хотя бы 1." if hp0 in (0, None) else "Ночью вы упали до 0 хитов, и вас не стабилизировали."]
    if a == 0:
        out.append("За ночь вы пришли в себя." if b else "Вы всё ещё при смерти: нужны лечение или стабилизация.")
    return out


def short_back(old, new, ctx):
    """Короткий отдых: что вернулось само — строки для итога привала."""
    T.sync_resources(old, ctx)
    was, out = {(r["key"], r["name"]): r["cur"] for r in old["resources"]}, []
    pact = min(ctx.pact[0], old["pact_used"]) - new["pact_used"] if ctx.pact else 0
    if pact > 0:
        out.append("ячейка договора" + (f" ×{pact}" if pact > 1 else ""))
    for r in new["resources"]:
        n = r["cur"] - was.get((r["key"], r["name"]), r["cur"])
        if n > 0 and r["max"] < 99:
            out.append(r["name"] + (f" +{n}" if r["max"] > 1 else ""))
    return out


def slots_back(levels):
    """[1, 1, 2] → «ячейка 1 круга ×2», «ячейка 2 круга»."""
    return [f"ячейка {n} круга" + (f" ×{levels.count(n)}" if levels.count(n) > 1 else "") for n in sorted(set(levels))]


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("rest_days",)          # отмена отдыха убирает и окно (restore_snapshot)

    def data_of(row):
        try:
            d = json.loads(row["data"] or "{}")
        except ValueError:
            d = {}
        return d if isinstance(d, dict) else {}

    def put(did, d, **cols):
        sets = "".join(f", {k} = ?" for k in cols)
        get_db().execute(f"UPDATE rest_days SET data = ?{sets} WHERE id = ?", (json.dumps(d, ensure_ascii=False), *cols.values(), did))

    # ------------------------------------------------------------------ отдых кончился
    def opened(row, nights, span, snap, more=None):
        """Конец долгого отдыха (rest_night.finish): по строке на героя, у которого есть игрок.
        nights — [(герой, состояние до, после, хиты в начале отдыха)], span — часы мира («22:10», «06:10») или None,
        more — {герой: что ещё положить в окно} (простой: days, res). Возвращает героев, у которых окно открылось."""
        db, shown = get_db(), set()
        roll0 = db.execute("SELECT COALESCE(MAX(id), 0) FROM roll_requests").fetchone()[0]
        for ch, old, new, hp0 in nights:
            useless, was = T.rest_useless(old, a.char_ctx(ch), hp0), {}
            temp, calm = 0, None
            if not useless and ch["status"] != "dead":
                temp = a.rest_choices.resilience(ch, new, [x[0] for x in nights if x[0]["status"] != "dead"])          # «Небесное сопротивление»: временные хиты
                calm = a.rest_choices.morning(ch, new)            # «Умиротворение» монаха
                if temp or calm:
                    a.save_char_state(ch["id"], new)
                ch, was = a.rest_choices.expire(ch, snap)
            for r in db.execute("SELECT id FROM rest_days WHERE character_id = ? AND status = 'open'", (ch["id"],)).fetchall():
                snap.row("rest_days", r["id"])          # вчерашнее: новое утро — новый список
                db.execute("UPDATE rest_days SET status = 'done' WHERE id = ?", (r["id"],))
            if not ch["owner_id"] or ch["status"] == "dead":
                continue
            ctx = a.char_ctx(ch)
            T.sync_resources(old, ctx)
            back, gain = back_rows(old, new, ctx, useless)
            if temp:
                back.append({"i": "u-shield", "n": "Временные хиты", "s": "Небесное сопротивление", "d": plus(temp)})
            if calm:
                back.append(calm)
            d = {"back": back, "roll0": roll0, "at": a.now(), "items": {}, "picks": {}, **(more or {}).get(ch["id"], {})}
            if span:
                d["from"], d["to"] = span
            if MC.back_view(new, ctx.dice):
                d["hd"] = 1                 # мультикласс: какие кости хитов вернулись — решает игрок
            if useless:
                d["why"] = why_rows(old, new, ctx, hp0)
            elif any((p.get("prep") or {}).get("limit") for p in MC.parts(ch["calc"])):
                d["prep"] = 1
            for p in db.execute("SELECT p.id, i.data FROM item_prompts p JOIN items i ON i.id = p.item_id"
                                " WHERE p.character_id = ? AND p.kind = 'recharge' AND p.status = 'open' ORDER BY p.id", (ch["id"],)):
                d["items"][str(p["id"])] = int(json.loads(p["data"] or "{}").get("charges") or 0)
            if not useless:
                d["picks"] = a.rest_choices.start(ch, "long", was)
            if not (gain or useless or d.get("prep") or d["items"] or d["picks"]):
                continue                    # был полон сил, выбирать нечего — хватит общей сцены
            did = db.execute("INSERT INTO rest_days (rest_id, campaign_id, character_id, data, created_at) VALUES (?, ?, ?, ?, ?)",
                             (row["id"], row["campaign_id"], ch["id"], json.dumps(d, ensure_ascii=False), a.now())).lastrowid
            snap._add(f"row:rest_days:{did}", None)
            shown.add(ch["id"])
            g.setdefault("owner_toasts", {})[(ch["owner_id"], ch["id"])] = ("own", None)          # всё это есть в окне: пересказ отдыха всплывашкой не нужен (notify_owner)
        return shown

    a.rest_day_open = opened

    def short_opened(row):
        """Конец короткого отдыха: окно только у тех, кому есть что выбрать (фаза зверя, модель доспеха, сопротивление…).
        Утреннее окно, где ещё не всё сделано, остаётся: из него уходит только то, что спрашивает новое."""
        db, rest = get_db(), data_of(row)
        entries = {r["character_id"]: r for r in db.execute("SELECT * FROM rest_dice WHERE rest_id = ? ORDER BY id", (row["id"],))}
        for ch in a.load_characters("c.id IN (%s)" % ",".join("?" * len(entries)), tuple(entries)) if entries else ():
            if not ch["owner_id"] or ch["status"] != "alive":
                continue
            picks = a.rest_choices.start(ch, "short")
            if not a.rest_choices.asks(ch, picks):
                continue
            for r in db.execute("SELECT * FROM rest_days WHERE character_id = ? AND status = 'open'", (ch["id"],)).fetchall():
                old = data_of(r)
                old["picks"] = {k: v for k, v in (old.get("picks") or {}).items() if k not in picks}
                put(r["id"], old, status="done" if old.get("kind") == "short" else "open")
            st, ctx, e = a.load_char_state(ch["id"]), a.char_ctx(ch), entries[ch["id"]]
            top, hp = T.max_hp(st, ctx), T.current_hp(st, ctx) or 0
            back = [{"k": "hp", "a": min(e["hp0"] if e["hp0"] is not None else hp, hp, top), "b": min(hp, top), "max": top}] if ctx.hp_max and top else []
            got = json.loads(e["back"] or "[]")
            if got:
                back.append({"i": "u-swirl", "n": "Вернулось", "s": ", ".join(got)})
            d = {"kind": "short", "back": back, "at": a.now(), "items": {}, "picks": picks, **({"from": rest["from"], "to": rest["to"]} if rest.get("from") else {})}
            db.execute("INSERT INTO rest_days (rest_id, campaign_id, character_id, data, created_at) VALUES (?, ?, ?, ?, ?)",
                       (row["id"], row["campaign_id"], ch["id"], json.dumps(d, ensure_ascii=False), a.now()))

    a.rest_day_short = short_opened

    def solo(ch, kind, old, st, snap):
        """Отдохнул один герой (кнопки Мастера на его карточке): то же своё окно, что и после отдыха отряда."""
        db, long = get_db(), kind == "long"
        rid = db.execute("INSERT INTO rests (campaign_id, kind, status, created_at, closed_at) VALUES (?, ?, 'closed', ?, ?)",
                         (ch["campaign_id"], kind, a.now(), a.now())).lastrowid
        snap._add(f"row:rests:{rid}", None)
        row = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
        if long:
            return opened(row, [(ch, old, st, T.current_hp(old, a.char_ctx(ch)))], None, snap)
        temp = a.rest_choices.resilience(ch, st)
        if temp:
            a.save_char_state(ch["id"], st)
        back = short_back(old, st, a.char_ctx(ch)) + ([f"временные хиты +{temp}"] if temp else [])
        db.execute("INSERT INTO rest_dice (rest_id, character_id, hp0, back, done) VALUES (?, ?, ?, ?, 1)",
                   (rid, ch["id"], T.current_hp(old, a.char_ctx(ch)), json.dumps(back, ensure_ascii=False)))
        short_opened(row)

    a.rest_day_solo = solo

    # ------------------------------------------------------------------ «На сегодня»
    def hd_row(ch, st, d):
        """Мультикласс: долгий отдых вернул половину костей хитов — какого вида, решает игрок (multiclass.back_view)."""
        if not d.get("hd"):
            return None
        rows, out = MC.back_view(st, a.char_ctx(ch).dice), {"k": "hd", "i": "u-dice", "n": "Какие кости хитов вернулись"}
        if not rows:
            return dict(out, ok=1, s="Осталось: " + ", ".join(f"к{p['die']} — {p['left']} из {p['max']}" for p in MC.pools(ch["calc"], st)))
        n = sum(r["got"] for r in rows)
        return dict(out, s=f"Вернулось {n}. Какие — решаете вы: нажмите кость, она вернётся вместо другой",
                    dice=[{"die": r["die"], "got": r["got"], "was": r["was"], "off": int(r["got"] >= min(r["was"], n))} for r in rows])

    def prep_many(ch, st, d):
        """Несколько классов готовят заклинания: одна строка, в ней каждый класс; список класса сохранён — он больше не спрашивается."""
        parts = [p for p in MC.parts(ch["calc"]) if (p.get("prep") or {}).get("limit")]
        if not d.get("prep") or not parts:
            return None
        out = {"k": "prep", "i": "u-book", "n": "Заклинания на день"}
        have = [(p, sum(1 for i in p["prep"]["ids"] if i in D.SPELLS_BY_ID)) for p in parts]
        text = "; ".join(f"{p['cls']['name'].lower()} — {n} из {p['prep']['limit']}" for p, n in have)
        left = [p["cls"]["id"] for p in parts if p["cls"]["id"] not in (d.get("kept") or []) and p["cls"]["id"] in (st.get("prep_left") or [p["cls"]["id"]])]
        if d["prep"] == "same" or not left or not st["prep_open"] or (st["prep_open"] != "gm" and (st["slots_used"] or st["pact_used"])):
            return dict(out, ok=1, s="Подготовлено: " + text)
        return dict(out, s="Подготовлено: " + text, url=url_for("character_prepare", cid=ch["id"], **{"as": left[0]}), same=any(n for _, n in have))

    def prep_row(ch, st, d):
        if ch["calc"].get("classes"):
            return prep_many(ch, st, d)
        prep = ch["calc"].get("prep") or {}
        if not d.get("prep") or not prep.get("limit"):
            return None
        names = [D.SPELLS_BY_ID[i]["name"] for i in prep["ids"] if i in D.SPELLS_BY_ID]
        out = {"k": "prep", "i": "u-book", "n": "Заклинания на день"}
        # выбор сделан: список сохранён, оставлен вчерашний или уже потрачена ячейка — менять поздно
        if d["prep"] == "same" or not st["prep_open"] or (st["prep_open"] != "gm" and (st["slots_used"] or st["pact_used"])):
            return dict(out, ok=1, s=f"Подготовлено {len(names)} из {prep['limit']}")
        text = ", ".join(names if len(names) <= 5 else names[:4]) + (f" и ещё {len(names) - 4}" if len(names) > 5 else "")
        book = sum(1 for i in ch["data"].get("spell_ids") or [] if (D.SPELLS_BY_ID.get(i) or {}).get("level")) if prep.get("book") else 999
        free = min(prep["limit"], book) - len(names)
        if not names and free <= 0:
            return None                     # книга волшебника пуста: готовить нечего
        if free > 0:
            text += (". " if text else "") + f"Можно подготовить {'ещё ' if names else ''}{free}"
        return dict(out, s=text or "Пока ничего не подготовлено", url=url_for("character_prepare", cid=ch["id"]), same=bool(names))

    def item_rows(d):
        out = []
        for pid, had in (d.get("items") or {}).items():
            r = get_db().execute("SELECT p.status, p.data AS asked, i.name, i.data FROM item_prompts p JOIN items i ON i.id = p.item_id WHERE p.id = ?", (int(pid),)).fetchone()
            if r is None:
                continue
            it, asked = json.loads(r["data"] or "{}"), json.loads(r["asked"] or "{}")
            n, top = int(it.get("charges") or 0), int(it.get("charges_max") or 0)
            row = {"k": "item", "id": int(pid), "i": "u-magic", "n": r["name"], "s": f"Зарядов {n} из {top}"}
            if r["status"] != "open":
                out.append(dict(row, ok=1, s=f"Зарядов {had} → {n} из {top}" if n > had else row["s"]))
                continue
            f = asked.get("formula") or it.get("recharge") or ""
            out.append(dict(row, f=pretty(f), v=f if f.isdigit() else "", max=max(0, top - n), url=url_for("item_prompt", pid=int(pid))))
        return out

    def roll_rows(ch, d):
        """Утренний спасбросок от болезни, когда Мастер о нём попросил: чем герой болен, строка не говорит."""
        out = []
        for r in get_db().execute("SELECT r.id, r.label, r.note, r.closed, r.meta, t.die1 FROM roll_requests r JOIN roll_request_to t ON t.request_id = r.id"
                                  " WHERE t.character_id = ? AND r.id > ? AND r.meta LIKE '%\"aff\"%' ORDER BY r.id", (ch["id"], d.get("roll0") or 0)):
            meta = json.loads(r["meta"] or "{}")
            if (meta.get("aff") or {}).get("act") != "day" or meta.get("self") or (r["closed"] and r["die1"] is None):
                continue
            row = {"k": "roll", "i": "u-ill", "n": a.roll_anon(r["label"]), "s": r["note"] or ""}
            out.append(dict(row, ok=1, s="Бросок записан") if r["die1"] is not None else dict(row, key=f"roll-{r['id']}-{ch['id']}"))
        return out

    def view(row, ch=None):
        """Окно целиком: что вернулось и что выбрать. left — сколько осталось."""
        d, ch = data_of(row), ch or a.get_character(row["character_id"])
        st = a.load_char_state(ch["id"])
        prep, hd = prep_row(ch, st, d), hd_row(ch, st, d)
        rows = [x for x in (prep, hd) if x] + item_rows(d) + (roll_rows(ch, d) if d.get("kind") != "short" else []) + a.rest_choices.views(ch, d.get("picks") or {})
        todo, more = [t for t in rows if not t.get("more")], [t for t in rows if t.get("more")]
        return {"id": row["id"], "url": url_for("rest_day", did=row["id"]), "name": ch["name"], "av": url_for("portrait_file", name=ch["portrait"]) if ch["portrait"] else "",
                "from": d.get("from", ""), "to": d.get("to", ""), "back": d.get("back") or [], "why": d.get("why") or [],
                "short": 1 if d.get("kind") == "short" else 0, "days": d.get("days", ""), "res": d.get("res") or [], "todo": todo, "more": more, "left": sum(1 for t in todo if not t.get("ok") and not t.get("idle"))}

    def mine(uid, chid=None):
        return get_db().execute("SELECT d.* FROM rest_days d JOIN characters ch ON ch.id = d.character_id WHERE d.status = 'open' AND ch.owner_id = ? AND ch.status != 'dead'"
                                + (" AND ch.id = ?" if chid else "") + " ORDER BY d.id", (uid, chid) if chid else (uid,)).fetchall()

    def auto(d):
        """Открывать ли окно само: его не отложили, и отдых был недавно."""
        try:
            return not d.get("later") and datetime.now() - datetime.strptime(d.get("at") or "", "%Y-%m-%d %H:%M:%S") < (FRESH_DAYS if d.get("days") else FRESH)
        except ValueError:
            return False

    def live(uid, out):
        """/live игрока: окна, которые открываются сами. Заряды и спасброски из списка своим окном не выскакивают (quiet)."""
        quiet, out["rest_days"] = set(), []
        for row in mine(uid):
            d = data_of(row)
            quiet |= {f"ip-{pid}" for pid in d.get("items") or {}}
            if auto(d):
                day = view(row)
                out["rest_days"].append(day)
                quiet |= {t["key"] for t in day["todo"] if t.get("key")}
        for p in out["prompts"] + out["rolls"]:
            if p["key"] in quiet:
                p["quiet"] = True

    a.rest_day_live = live

    def left_for(ch):
        """«Отряд», «Герой»: что осталось после отдыха — {"id", "url", "names", "ic", "after"} или None. Только хозяину героя."""
        me = a.current_user()
        if not me or a.is_admin() or ch["owner_id"] != me["id"]:
            return None
        for row in mine(me["id"], ch["id"]):
            day = view(row, ch)
            if day["left"]:
                return {"id": day["id"], "url": day["url"], "names": [t["n"] for t in day["todo"] if not t.get("ok") and not t.get("idle")],
                        "ic": "u-hourglass" if day["days"] else "u-rest-short" if day["short"] else "u-rest-long", "after": "простоя" if day["days"] else "отдыха"}
        return None

    app.jinja_env.globals["rest_day_left"] = left_for

    def after_days(ch):
        """Итог простоя: адрес окна, которое идёт следом, пока его не закрыли. Только хозяину героя."""
        me = a.current_user()
        rows = mine(me["id"], ch["id"]) if me and ch["owner_id"] == me["id"] else []
        return next((url_for("rest_day", did=r["id"]) for r in rows if data_of(r).get("days")), "")

    app.jinja_env.globals["rest_day_after"] = after_days

    def prepared(chid, cls=None):
        """Список на день сохранён без перемен: это «Как вчера». cls — класс героя-мультикласса: остальные ещё спросят."""
        for row in get_db().execute("SELECT * FROM rest_days WHERE character_id = ? AND status = 'open'", (chid,)).fetchall():
            d = data_of(row)
            if d.get("prep"):
                put(row["id"], dict(d, kept=sorted({*(d.get("kept") or []), cls})) if cls else dict(d, prep="same"))

    a.rest_day_prepared = prepared

    # ------------------------------------------------------------------ нажатия
    @app.route("/rest-day/<int:did>", methods=["GET", "POST"])
    @a.login_required
    def rest_day(did):
        """Окно «Что дал отдых»: GET — как сейчас; POST do = open | later | done | same | hd (die | done) | set (row, part, v)."""
        db = get_db()
        row = db.execute("SELECT * FROM rest_days WHERE id = ?", (did,)).fetchone()
        if row is None:
            abort(404)
        ch = a.get_character(row["character_id"])
        if not a.can_edit(ch):
            abort(403)
        if request.method == "GET":
            return {"ok": True, "day": view(row, ch) if row["status"] == "open" else None}
        if row["status"] != "open":
            return {"ok": True, "day": None}          # закрыли на другом устройстве
        d, do = data_of(row), request.form.get("do")
        if do == "open":
            put(did, dict(d, later=0, at=a.now()))
        elif do == "later":
            put(did, dict(d, later=1))
        elif do == "done":
            put(did, d, status="done")
        elif do == "same" and d.get("prep"):
            put(did, dict(d, prep="same"))
        elif do == "hd" and d.get("hd"):
            st, notes, snap = a.load_char_state(ch["id"]), [], a.Snapshot().char(ch["id"])
            T.apply(st, a.char_ctx(ch), {"op": "hd_back", "die": request.form.get("die"), "done": request.form.get("done")}, notes)
            a.save_char_state(ch["id"], st)
            a.log_event(row["campaign_id"], notes, kind="track", undo=snap.dump(), private_to=ch["owner_id"])
        elif do == "set":
            error = choose(row, ch, d, request.form)
            if error:
                return {"ok": False, "error": error}, 400
            ch = a.get_character(ch["id"])
        else:
            abort(400)
        a.bump(row["campaign_id"])
        db.commit()
        row = db.execute("SELECT * FROM rest_days WHERE id = ?", (did,)).fetchone()
        return {"ok": True, "day": view(row, ch) if do != "done" and do != "later" else None}

    def choose(row, ch, d, form):
        """Выбор героя (turntables/rest_choices.py): пишется сразу, одной отменяемой записью в журнале — её видит только хозяин."""
        snap = a.Snapshot().row("rest_days", row["id"])
        error, said = a.rest_choices.put(ch, d.get("picks") or {}, form, snap)
        if not error:
            put(row["id"], d)
            a.log_event(row["campaign_id"], f"{ch['name']}: {said}", kind="track", undo=snap.dump(), private_to=ch["owner_id"])
        return error

    @app.route("/rest-day/<int:did>/list")
    @a.login_required
    def rest_day_list(did):
        """Из чего выбирать в строке row, в поле part: вещи сумки, заклинания, владения. Сам список в /live не ездит — он длинный."""
        row = get_db().execute("SELECT * FROM rest_days WHERE id = ? AND status = 'open'", (did,)).fetchone()
        if row is None:
            abort(404)
        ch = a.get_character(row["character_id"])
        if not a.can_edit(ch):
            abort(403)
        return {"ok": True, "opts": a.rest_choices.options(ch, data_of(row).get("picks") or {}, request.args.get("row") or "", request.args.get("part") or "")}
