"""Работы с инструментами за отдых: одна работа героя за один отдых.

Короткий отдых — в самом окне отдыха и в сцене «Привал»: память лежит в rests.data["works"][id героя].
Долгий — строкой «Чем заняться на привале» в «Можно сменить» окна «Что дал отдых» (turntables/rest_choices.py), память — в самой строке.
Вещь ложится в сумку, всё — одной отменяемой записью в журнале. Золото на отдыхе не тратится: уходят вещи из сумки героя —
алхимическое сырьё, древесина, ткань (STUFF; их покупают или находят заранее). На горячую еду — порция припасов стола (food.py, meal).

Горячая еда повара: пока отдых идёт, каждая кость хитов даёт ещё 1 хит — повару и пяти другим, кто первым потратит кость.
Сварить можно и после чужих костей: прибавка догоняет.

Подключение: install(app_module) в конце app.py, после tool_uses, rest_choices, feat_dice и fx_table.
"""
import json
import re

from flask import abort, request
from werkzeug.datastructures import MultiDict

from turntables import dnd_data as D
from turntables import inventory as I
from turntables import marks as M

EATERS = 6                    # повар и до пяти союзников
SHOES, SHOE_HOURS, SHOE_MAX = "tool:shoes", 10, 6
CP = {"пм": 1000, "зм": 100, "эм": 50, "см": 10, "мм": 1}
ALCHEMY = ["acid-vial", "alchemists-fire", "antitoxin", "oil", "perfume", "soap"]
STUFF = {"alchemy": "stuff-alchemy", "arrows": "stuff-wood", "outfit": "stuff-cloth"}          # что тратит работа: запись справочника
ARROWS = {"short": 5, "long": 12}
TOTAL = (1, 60, "Итог проверки")
MENDS = ("mendwood", "mendcloth")          # починка вещи сцены: turntables/break_tools.py

# ключ: название, когда, значок, что получится; pick — выбор, num — итог проверки (характеристика), what — подпись поля «что именно»
WORKS = {
    "cook": {"n": "Горячая еда", "i": "u-food", "when": "short", "s": "Повару и ещё пятерым — плюс 1 хит за каждую кость хитов этого отдыха"},
    "alchemy": {"n": "Алхимия", "i": "u-potion", "when": "long", "s": "Одна порция. Уйдёт сырья на половину её цены", "pick": "Что варите"},
    "water": {"n": "Чистая вода", "i": "u-water", "when": "any", "s": {"short": "1 галлон питьевой воды", "long": "До 6 галлонов питьевой воды"}},
    "shelter": {"n": "Временное укрытие", "i": "u-home", "when": "long", "s": "Хватит на весь отряд. Развалится через 1к3 дня"},
    "shoes": {"n": "Починка обуви", "i": "u-footprints", "when": "long", "s": "Отряд, до шести героев: сутки до 10 часов пути в день без спасбросков от истощения"},
    "heel": {"n": "Тайник в обуви", "i": "u-door-secret", "when": "long", "s": "Вещь до 3 дюймов в длину. Итог проверки — Сл найти тайник", "num": "int"},
    "disguise": {"n": "Обличье", "i": "u-user", "when": "long", "s": "Весит 1 фунт, надевается за минуту", "what": "Кем нарядиться"},
    "forge": {"n": "Подделка", "i": "u-scroll", "when": "short", "s": "Одна страница. Итог проверки — Сл заметить подделку", "num": "int", "what": "Что за бумага"},
    "forge4": {"n": "Подделка", "i": "u-scroll", "when": "long", "s": "До 4 страниц. Итог проверки — Сл заметить подделку", "num": "int", "what": "Что за бумага"},
    "song": {"n": "Своя мелодия", "i": "u-sound", "when": "long", "s": "Ноты и слова лягут в сумку", "what": "Название мелодии"},
    "sketch": {"n": "Рисунок", "i": "u-palette", "when": "any", "s": {"short": "Грубый набросок того, что вы видели", "long": "Картина того, что вы видели"}, "what": "Что на рисунке"},
    "trap": {"n": "Своя ловушка", "i": "u-trap", "when": "short", "s": "Итог проверки — Сл заметить и обезвредить", "num": "dex", "what": "Из чего ловушка"},
    "outfit": {"n": "Новый наряд", "i": "u-brush", "when": "long", "s": "Одежда на одного", "what": "Что за наряд"},
    "mendwood": {"n": "Починка дерева", "i": "u-undo", "when": "short", "s": "Одна повреждённая вещь снова цела. Сломанную — если Мастер разрешит", "pick": "Что чините"},
    "mendcloth": {"n": "Починка ткани", "i": "u-undo", "when": "short", "s": "Одна повреждённая вещь снова цела. Сломанную — если Мастер разрешит", "pick": "Что чините"},
    "arrows": {"n": "Стрелы", "i": "u-combat", "when": "any", "s": {"short": "До 5 стрел", "long": "До 12 стрел"}},
}


def cost_of(rec):
    """Цена справочника в медных: «50 зм» → 5000."""
    m = re.match(r"\s*([\d.,]+)\s*(пм|зм|эм|см|мм)", str(rec.get("cost") or ""))
    return round(float(m.group(1).replace(",", ".")) * CP[m.group(2)]) if m else 0


def price_text(cp):
    out = []
    for name in ("зм", "см", "мм"):
        n, cp = divmod(cp, CP[name])
        if n:
            out.append(f"{n} {name}")
    return " ".join(out) or "даром"


def install(a):
    app, get_db = a.app, a.get_db

    def told(work, kind):
        s = WORKS[work]["s"]
        return s[kind] if isinstance(s, dict) else s

    def can(ch, kind):
        """Работы героя на этом отдыхе: [(ключ, инструмент)]."""
        out = []
        for t in a.tool_owned(ch) if ch["calc"]["abilities"] else []:
            for s in a.tool_entry(t["eid"], ch["campaign_id"])["special"]:
                out += [(w, t) for w in s["works"] if WORKS[w]["when"] in (kind, "any") and w not in [x for x, _ in out] and (w not in MENDS or a.break_rest_things(ch, w))]
        return out

    # ------------------------------------------------------------------ сырьё в сумке
    def stock(ch, w):
        """Сырьё героя для работы: [(строка сумки, сколько в ней)]; алхимическое — в медных, начатая штука — без data["spent"]."""
        rec, out = I.GEAR.get(STUFF[w]) or {}, []
        for i in a.load_items(ch["id"]):
            d = i["data"]
            if i["qty"] <= 0 or d.get("unid") or not (d.get("srd") == STUFF[w] or not d.get("srd") and i["name"].casefold() == rec.get("name", "").casefold()):
                continue
            out.append((i, i["qty"] * CP["зм"] - int(d.get("spent") or 0) if w == "alchemy" else i["qty"]))
        return out

    def have(ch, w):
        return sum(n for _, n in stock(ch, w))

    def spend(ch, w, n, snap):
        """Списать сырьё; что кончилось — исчезает из сумки."""
        db = get_db()
        for i, has in stock(ch, w):
            take = min(n, has)
            if take <= 0:
                continue
            snap.item(i["id"])
            n, left, data = n - take, has - take, {k: v for k, v in i["data"].items() if k != "spent"}
            if w == "alchemy":
                left, part = -(-left // CP["зм"]), -left % CP["зм"]
                if part:
                    data["spent"] = part
            if left:
                db.execute("UPDATE items SET qty = ?, data = ? WHERE id = ?", (left, json.dumps(data, ensure_ascii=False), i["id"]))
            else:
                db.execute("DELETE FROM items WHERE id = ?", (i["id"],))

    def listed(food):
        return ", ".join(name + (f" ×{n}" if n > 1 else "") for name, n in food)

    def need(ch, w):
        """Чего требует работа: {"ok", "t": строка под описанием} или None — ничего не тратит."""
        if w == "cook":
            food = a.food_meal(ch)
            return {"ok": 0, "t": "Нужна порция припасов: еды не хватает"} if food is None else {"ok": 1, "t": f"Уйдёт: {listed(food)}"} if food else None
        if w not in STUFF:
            return None
        n = have(ch, w)
        if w == "alchemy":
            return {"ok": 1, "t": f"В сумке сырья на {price_text(n)}"} if n else {"ok": 0, "t": "В сумке нет алхимического сырья"}
        if w == "arrows":
            return {"ok": 1, "t": f"В сумке древесины: на {n} {'стрелу' if n % 10 == 1 and n % 100 != 11 else 'стрел'}"} if n else {"ok": 0, "t": "В сумке нет древесины для стрел"}
        return {"ok": 1, "t": f"Ткани и ниток в сумке: {n}, уйдёт 1"} if n else {"ok": 0, "t": "В сумке нет ткани и ниток"}

    def view(ch, kind, done=None, url=""):
        """Блок «Чем заняться на привале» для static/tool-uses.js; None — делать нечего."""
        got = can(ch, kind)
        if not got and not done:
            return None
        rows, sheet = [], None
        for w, t in [] if done else got:
            spec, r = WORKS[w], {"id": w, "n": WORKS[w]["n"], "i": WORKS[w]["i"], "tool": t["name"], "s": told(w, kind)}
            if t["bag"] is False:
                r["no"] = 1
            if want := need(ch, w):
                r["need"] = want
            if spec.get("what"):
                r["what"] = spec["what"]
            if spec.get("num"):
                sheet = sheet or a.check_sheet(ch)
                r["num"] = a.tool_rows(ch, t["id"], sheet)[f"tl:{t['id']}:{spec['num']}"]["bonus"]
                r["ab"] = {"int": "Интеллект", "dex": "Ловкость"}[spec["num"]]
            if w in MENDS:
                r["pick"] = {"n": spec["pick"], "opts": [{"id": x["key"], "n": x["name"], "s": x["word"]} for x in a.break_rest_things(ch, w)]}
            elif spec.get("pick"):
                has = have(ch, w)
                r["pick"] = {"n": spec["pick"], "opts": [{"id": g["id"], "n": g["name"], "s": f"сырья на {price_text(cost_of(g) // 2)}", **({"no": 1} if cost_of(g) // 2 > has else {})}
                                                         for g in map(I.GEAR.get, ALCHEMY) if g]}
            rows.append(r)
        return {"url": url, "list": rows, "done": (done or {}).get("t") or ""}

    # ------------------------------------------------------------------ что получается
    def add_item(ch, snap, name, kind, weight, data, qty=1):
        """Вещь в сумку; такая же уже лежит — прибавить к стопке."""
        db = get_db()
        same = next((i for i in a.load_items(ch["id"]) if i["name"] == name and i["kind"] == kind and not i["data"].get("equipped") and i["data"].get("notes", "") == data.get("notes", "")), None)
        if same:
            snap.item(same["id"])
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (qty, same["id"]))
            return
        top = db.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0]
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                         (ch["id"], name, kind, qty, weight, json.dumps(data, ensure_ascii=False), top, a.now())).lastrowid
        snap._add(f"item:{iid}", None)

    def ready(ch, snap, rec, qty=1):
        _, kind, _, weight, data = I.clean_item(MultiDict(I.catalog_form(rec["name"])))
        add_item(ch, snap, rec["name"], kind, weight, data, qty)

    def own(ch, snap, name, notes, weight=0, kind="other"):
        add_item(ch, snap, name[:100], kind, weight, {"notes": notes})

    def fill_water(ch, gal, snap):
        """Чистая вода — в пустую посуду стола героя (turntables/food.py). → сколько влилось."""
        c = a.food_ctx(ch["campaign_id"])
        t = next((t for t in a.food_tables(c) if any(e["key"] == f"pc:{ch['id']}" for e in t["eaters"])), None)
        left = gal
        for x in a.food_skins(c, t)[2] if t else []:
            add = min(left, x["full"] - x["now"])
            if add <= 0:
                continue
            left, now, rid = left - add, round(x["now"] + add, 3), int(x["id"][1:])
            data = {k: v for k, v in x["data"].items() if k != "water"}
            if now < x["full"]:
                data["water"] = now
            table = "items" if x["id"][0] == "i" else "loot"
            snap.item(rid) if table == "items" else snap.row("loot", rid)
            get_db().execute(f"UPDATE {table} SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), rid))
        return round(gal - left, 2)

    def make(ch, kind, form, snap):
        """Сделать работу. → (ошибка, {"id", "t": что вышло, "all": видит весь отряд})."""
        w = form.get("v") or ""
        if w not in [x for x, _ in can(ch, kind)]:
            return "Такой работы нет.", None
        spec, what, num = WORKS[w], " ".join((form.get("what") or "").split())[:60], form.get("num")
        if spec.get("what") and not what:
            return f"Впишите: {spec['what'].lower()}.", None
        if spec.get("num"):
            if not str(num or "").isdigit() or not TOTAL[0] <= int(num) <= TOTAL[1]:
                return f"Впишите итог проверки: от {TOTAL[0]} до {TOTAL[1]}.", None
            num = int(num)
        text, shared, want = "", False, need(ch, w)
        if want and not want["ok"]:
            return want["t"] + ".", None
        if w == "cook":
            food = a.food_meal(ch, snap)
            text, shared = "Горячая еда: плюс 1 хит за каждую кость хитов" + (f". Ушло: {listed(food)}" if food else ""), True
        elif w == "alchemy":
            rec = I.GEAR.get(form.get("pick")) if form.get("pick") in ALCHEMY else None
            if rec is None:
                return "Выберите, что варите.", None
            price, has = cost_of(rec) // 2, have(ch, w)
            if price > has:
                return f"Не хватает сырья: нужно на {price_text(price)}, в сумке на {price_text(has)}.", None
            spend(ch, w, price, snap)
            ready(ch, snap, rec)
            text = f"{rec['name']}, ушло сырья на {price_text(price)}"
        elif w == "water":
            gal = 1 if kind == "short" else 6
            got = fill_water(ch, gal, snap)
            text, shared = f"Чистая вода, {gal} гал." + (f" В посуду влилось {got:g}" if got else ""), True
        elif w == "shelter":
            text, shared = "Временное укрытие: развалится через 1к3 дня", True
        elif w == "shoes":
            party = [c for c in a.load_characters("c.campaign_id = ? AND c.status = 'alive' AND c.owner_id IS NOT NULL", (ch["campaign_id"],)) if not c.get("unknown")]
            party = sorted(party, key=lambda c: c["id"] != ch["id"])[:SHOE_MAX]
            for c in party:
                snap.char(c["id"])
                st = a.load_char_state(c["id"])
                M.add(st, "other", "Починенная обувь", src=SHOES, mins=1440, note=f"До {SHOE_HOURS} часов пути в день без спасбросков от истощения")
                a.save_char_state(c["id"], st)
            text, shared = "Починка обуви: " + ", ".join(c["name"] for c in party), True
        elif w == "heel":
            own(ch, snap, "Обувь с тайником", f"Тайник: вещь до 3 дюймов в длину, дюйм в ширину и высоту. Сл найти — {num}.", 2, "gear")
            text = f"Тайник в обуви, Сл найти {num}"
        elif w == "disguise":
            own(ch, snap, f"Обличье: {what}", "Надеть — 1 минута. Одно обличье не привлекает внимания.", 1, "gear")
            text = f"Обличье: {what}"
        elif w in ("forge", "forge4"):
            own(ch, snap, f"Поддельная бумага: {what}", f"{'1 страница' if w == 'forge' else 'До 4 страниц'}. Сл заметить подделку — {num}.")
            text = f"Поддельная бумага: {what}, Сл {num}"
        elif w == "song":
            own(ch, snap, f"Ноты: {what}", "Своя мелодия со словами.")
            text = f"Мелодия «{what}»"
        elif w == "sketch":
            own(ch, snap, f"{'Набросок' if kind == 'short' else 'Картина'}: {what}", "Нарисовано по памяти.")
            text = f"{'Набросок' if kind == 'short' else 'Картина'}: {what}"
        elif w == "trap":
            own(ch, snap, f"Ловушка: {what}", f"Сл заметить и обезвредить — {num}. Урон — по материалам или {num // 2}, решает Мастер.", 1, "gear")
            text = f"Ловушка: {what}, Сл {num}"
        elif w == "outfit":
            spend(ch, w, 1, snap)
            own(ch, snap, f"Наряд: {what}", "Сшит своими руками.", 4, "gear")
            text = f"Наряд: {what}"
        elif w in MENDS:
            error, text, shared = a.break_rest_mend(ch, form.get("pick"), snap, (a.open_rest(ch["campaign_id"]) or {"id": None})["id"], w)
            if error:
                return error, None
        elif w == "arrows":
            n = min(ARROWS[kind], have(ch, w))
            spend(ch, w, n, snap)
            ready(ch, snap, I.GEAR["arrows"], n)
            text = f"Стрелы ×{n}"
        return "", {"id": w, "t": text, **({"all": 1} if shared else {})}

    # ------------------------------------------------------------------ долгий отдых: строка окна «Что дал отдых»
    class Craft:
        id, name, icon, k, need, when = "toolwork", "Чем заняться на привале", "u-wrench", "work", "free", "long"

        def has(self, h):
            return bool(can(h.ch, "long"))

        def value(self, h):
            return ""

        def done(self, h, m):
            return bool(m.get("ok"))

        def view(self, h, m):
            v = view(h.ch, "long", m.get("made")) or {"list": [], "done": ""}
            return {"work": v, "s": v["done"] or ", ".join(x["n"] for x in v["list"]), "v": [v["done"]] if v["done"] else [], **({"final": 1} if v["done"] else {})}

        def options(self, h, m, part):
            return []

        def put(self, h, m, form, snap):
            if m.get("made"):
                return "За этот отдых работа уже сделана."
            error, made = make(h.ch, "long", form, snap)
            if not error:
                m.update(ok=1, made=made)
                if made.get("all"):
                    a.log_event(h.ch["campaign_id"], f"{h.ch['name']}: {made['t']}", kind="rest")
            return error

        def same(self, h, m, snap):
            return "Выберите работу."

    a.rest_choices.ROWS.append(Craft())

    # ------------------------------------------------------------------ короткий отдых
    def works_of(rest):
        return (json.loads(rest["data"] or "{}") or {}).get("works") or {}

    def give_back(rest_id, chid):
        """Мастер не разрешил починить сломанное, или игрок передумал: пока отдых идёт, работу можно выбрать заново."""
        rest = get_db().execute("SELECT * FROM rests WHERE id = ?", (rest_id or 0,)).fetchone()
        data = json.loads(rest["data"] or "{}") or {} if rest and rest["status"] == "open" else {}
        if (data.get("works") or {}).get(str(chid), {}).get("id") in MENDS:
            del data["works"][str(chid)]
            get_db().execute("UPDATE rests SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), rest_id))

    a.tool_rest_back = give_back

    def cooked(rest):
        return next((int(c) for c, w in works_of(rest).items() if w["id"] == "cook"), None)

    def spent(dice):
        return sum(1 for d in dice if d.get("locked") and not d.get("x"))

    def fed(dice):
        return sum(1 for d in dice if d.get("x") == "cook")

    def eats(rest, chid):
        """Достанется ли герою еда: повар и первые пять, кто потратил кость."""
        cook = cooked(rest)
        if cook is None:
            return False
        if cook == chid:
            return True
        rows = get_db().execute("SELECT character_id, dice FROM rest_dice WHERE rest_id = ?", (rest["id"],)).fetchall()
        others = {r["character_id"] for r in rows if r["character_id"] != cook and fed(json.loads(r["dice"] or "[]"))}
        return chid in others or len(others) < EATERS - 1

    def serve(ch, st, dice):
        """Прибавка за кости, за которые её ещё не было (на месте). → сколько хитов."""
        n = spent(dice) - fed(dice)
        if n <= 0 or any(m.get("hdh") == 2 for m in st.get("marks") or []):          # болезнь: кости хитов не лечат — и еда не помогает
            return 0
        a.tracker.heal(st, a.char_ctx(ch), n, [])
        dice += [{"x": "cook", "name": "Горячая еда", "locked": True, "heal": 1} for _ in range(n)]
        return n

    auto = a.rest_auto

    def rest_auto(ch, st, dice):
        out = auto(ch, st, dice)
        rest = a.open_rest(ch["campaign_id"])
        if rest and eats(rest, ch["id"]):
            n = serve(ch, st, dice)
            out = out + ([("Горячая еда", n)] if n else [])
        return out

    a.rest_auto = rest_auto

    def short_view(ch, rest):
        """Блок отдыха: работы героя, что он уже сделал, есть ли еда."""
        if not rest or rest["status"] != "open" or rest["kind"] != "short":
            return None
        v = view(ch, "short", works_of(rest).get(str(ch["id"])), a.url_for("rest_work", rid=rest["id"], chid=ch["id"]))
        cook = cooked(rest)
        meal = "Горячая еда: плюс 1 хит за каждую кость хитов" if cook and eats(rest, ch["id"]) else ""
        if not v and not meal:
            return None
        return dict(v or {"url": "", "list": [], "done": ""}, meal=meal if cook != ch["id"] else "")

    app.jinja_env.globals["rest_work_view"] = short_view

    live = a.rest_live

    def rest_live(cids, uid=None, admin=False):
        out = live(cids, uid, admin)
        for r in out:
            rest = None
            for h in r["heroes"]:
                if h.get("url") and not h["done"]:
                    rest = rest or get_db().execute("SELECT * FROM rests WHERE id = ?", (r["id"],)).fetchone()
                    v = short_view(a.get_character(h["id"]), rest)
                    if v:
                        h["work"] = v
        return out

    a.rest_live = rest_live

    @app.route("/rest/<int:rid>/<int:chid>/work", methods=["POST"])
    @a.login_required
    def rest_work(rid, chid):
        """Работа с инструментом на коротком отдыхе: v — какая, pick, what, num — подробности."""
        rest, entry, ch = a.rest_entry(rid, chid)
        db = get_db()
        if rest["kind"] != "short" or ch["status"] == "dead":
            abort(400)
        if rest["status"] != "open" or entry["done"]:
            return {"ok": False, "error": "Отдых уже закончен."}, 400
        if str(chid) in works_of(rest):
            return {"ok": False, "error": "За этот отдых работа уже сделана."}, 400
        snap = a.Snapshot().row("rests", rid)
        error, made = make(ch, "short", request.form, snap)
        if error:
            return {"ok": False, "error": error}, 400
        data = json.loads(rest["data"] or "{}") or {}
        data.setdefault("works", {})[str(chid)] = made
        db.execute("UPDATE rests SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), rid))
        heal = 0
        if made["id"] == "cook":            # кто уже потратил кости — получает прибавку сразу
            rest = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
            rows = db.execute("SELECT * FROM rest_dice WHERE rest_id = ? ORDER BY character_id != ?, id", (rid, chid)).fetchall()
            for r in rows:
                dice = json.loads(r["dice"] or "[]")
                eater = a.get_character(r["character_id"])
                if not spent(dice) or eater["status"] == "dead" or not eats(rest, r["character_id"]):
                    continue
                snap.char(eater["id"]).row("rest_dice", r["id"])
                st, last = a.load_char_state(eater["id"]), dice.pop() if dice and not dice[-1].get("locked") else None          # добавленный кубик ещё ждёт числа — он всегда последний
                n = serve(eater, st, dice)
                a.save_char_state(eater["id"], st)
                db.execute("UPDATE rest_dice SET dice = ? WHERE id = ?", (json.dumps(dice + ([last] if last else []), ensure_ascii=False), r["id"]))
                heal = n if eater["id"] == chid else heal
        a.log_event(ch["campaign_id"], f"{ch['name']}: {made['t']}", kind="rest", undo=snap.dump(), **({} if made.get("all") else {"private_to": ch["owner_id"]}))
        a.bump(ch["campaign_id"])
        db.commit()
        rest = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
        return {"ok": True, "work": short_view(ch, rest), "heal": heal}

    def shoes(ch):
        """Починенная обувь: сколько часов пути в день без спасбросков от истощения; 0 — обычная."""
        return SHOE_HOURS if any(m.get("src") == SHOES for m in a.load_char_state(ch["id"]).get("marks") or []) else 0

    a.tool_shoes = shoes
    a.tool_works_can = can
