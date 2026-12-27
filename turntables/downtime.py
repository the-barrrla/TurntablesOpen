"""Простой между приключениями.

Мастер объявляет простой: где отряд и сколько дней. Каждый герой набирает занятия на эти дни и решает, как живёт. Потом игроки
по очереди бросают настоящие кости, осложнение сначала видит Мастер, и в конце всё записывается разом: монеты, полный отдых,
вещи, владения, часы мира. Правила и числа — turntables/downtime_rules.py, здесь — ход, права, запись и экраны.

Как хранится: downtimes — один простой (status plan | rolls | done | cancelled), downtime_heroes — выбор каждого героя (у каждого
своя строка: два игрока с телефонов не затирают друг друга). До «Завершить простой» в листах не меняется ничего, поэтому отменить
объявленный простой можно без следа. Завершение — одна запись в логе с одним снимком: «Отменить» возвращает всё и снова открывает
простой на бросках. Начатое ремесло, свитки, учёба и прерванные недельные дела лежат в состоянии героя: st["works"].

Что решил Мастер (22.12.2026): за не выбравшего игрока Мастер каждый раз решает сам; осложнение и дальние последствия — сначала
Мастеру; тайное занятие (галочка «Не показывать отряду») остальным и телевизору не отдаёт ничего, кроме «по своим делам».

Ремесло вместе (решение Мастера 23.12.2026): герой выбрал вещь — у тех, кто владеет инструментом и свободен, карточка «Присоединиться»
(Table.offers). Помощь лежит в строке помощника ("of" — чья вещь), общий счёт дней выводится из строк (Table.team), сроки после каждого
изменения сходятся заново (retune). Материалы платит и вещь получает тот, кто начал.

Подключение: install(app_module) в конце app.py, после lodging и clock_effects.
"""
import copy
import json
from datetime import datetime

from flask import abort, flash, g, has_app_context, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from turntables import downtime_rules as R
from turntables import inventory, lodging, money, multiclass, packs
from turntables import proficiencies as P
from turntables import rule_nums as RN
from turntables import world_calendar as wcal

SCHEMA = """
CREATE TABLE IF NOT EXISTS downtimes (             -- простой между приключениями
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'plan',      -- plan | rolls | done | cancelled
    days        INTEGER NOT NULL,
    place       TEXT NOT NULL DEFAULT '',
    data        TEXT NOT NULL DEFAULT '{}',        -- {"from": часы мира в начале, "waive": жизнь бесплатна, "now": кто бросает, "cut", "full", "nums": свои числа правил на начало}
    created_at  TEXT NOT NULL,
    closed_at   TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS downtimes_campaign ON downtimes (campaign_id, status);
CREATE TABLE IF NOT EXISTS downtime_heroes (       -- выбор героя: {"life", "acts", "ready", "by_gm", "payer", "payok", "free", "end"}
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    downtime_id  INTEGER NOT NULL REFERENCES downtimes(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    data         TEXT NOT NULL DEFAULT '{}',
    UNIQUE (downtime_id, character_id)
);
"""
TS = "%Y-%m-%d %H:%M:%S"
TV_DONE = 150           # сколько секунд итог держится на телевизоре после завершения
SECRET_TV = {"tv": "по своим делам", "place": "inn", "ic": "u-user"}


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


def install(a):
    app, get_db = a.app, a.get_db
    R.numbers = lambda: g.get("_dt_nums", RN.BOOK) if has_app_context() else RN.BOOK       # числа открытого простоя: Table и start

    # ------------------------------------------------------------------ что лежит в базе
    def row_of(did):
        row = get_db().execute("SELECT * FROM downtimes WHERE id = ?", (did,)).fetchone()
        if row is None:
            abort(404)
        return row

    def current(cid):
        """Идущий простой кампании или None."""
        return get_db().execute("SELECT * FROM downtimes WHERE campaign_id = ? AND status IN ('plan', 'rolls') ORDER BY id DESC LIMIT 1", (cid,)).fetchone()

    def world_time(cid):
        return get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def equipment():
        return inventory.WEAPONS, inventory.ARMOR, inventory.GEAR

    def picks(did):
        return {r["character_id"]: jload(r["data"]) for r in get_db().execute("SELECT * FROM downtime_heroes WHERE downtime_id = ? ORDER BY id", (did,))}

    def save_pick(did, chid, d):
        get_db().execute("UPDATE downtime_heroes SET data = ? WHERE downtime_id = ? AND character_id = ?", (dumps(d), did, chid))

    def save_row(row, data, **cols):
        sets = "".join(f", {k} = ?" for k in cols)
        get_db().execute(f"UPDATE downtimes SET data = ?{sets} WHERE id = ?", (dumps(data), *cols.values(), row["id"]))

    # ------------------------------------------------------------------ герой глазами правил
    def person(ch, st=None):
        """Герой для downtime_rules: кошелёк, бонусы проверок, владения, оружие, заклинания, начатые дела."""
        st = st or a.load_char_state(ch["id"])
        calc = ch["calc"]
        b = {r["key"]: r["bonus_n"] for _, rows in a.check_sheet(ch)["groups"] for r in rows}
        own, prof = set(calc["proficiencies"]["owned"]), calc.get("prof_n", 2)
        mod = {x["id"]: a.dnd_data.mod(x["score"]) for x in calc["abilities"]}
        tools = [k for k in own if k.startswith("tool:")]
        b["tools"] = mod["int"] + (prof if tools else 0)
        if own & set(P.tool_ids("music")):
            b["music"] = mod["cha"] + prof
        expert = any("воровск" in str(x).lower() or "thieves" in str(x).lower() for x in calc.get("tool_expertise") or [])
        b["thief"] = mod["dex"] + (prof * (2 if expert else 1) if "tool:thieves-tools" in own else 0)
        game = {"ins": mod["wis"] + prof, "dec": mod["cha"] + prof, "inti": mod["cha"] + prof} if own & set(P.tool_ids("games")) else None
        arms = [inventory.weapon_attack(i, calc) for i in a.load_items(ch["id"]) if i["kind"] == "weapon" and i["qty"] > 0]
        arm = max(arms, key=lambda w: int(w["to_hit"].replace("−", "-")), default=None)
        spells = {s["id"]: {"id": s["id"], "n": s["name"], "lvl": s["level"]} for s in calc["spells"] if s.get("mode") != "book"}
        return {"id": ch["id"], "cp": money.total(st["coins"]), "int": mod["int"], "hd": max((d["die"] for d in multiclass.calc_dice(calc)), default=8), "b": b, "own": own,
                "weapon": {"n": arm["name"], "b": int(arm["to_hit"].replace("−", "-"))} if arm else None, "game": game,
                "spells": sorted(spells.values(), key=lambda s: (s["lvl"], s["n"].casefold())), "ills": a.rest_ills(ch),
                "works": st["works"], "lodging": st.get("lodging"), "level": calc["level"]}

    class Table:
        """Простой целиком: строка, герои, их расчёты и счета. Собирается один раз на запрос."""

        def __init__(self, row):
            self.row, self.id, self.cid, self.days, self.status = row, row["id"], row["campaign_id"], row["days"], row["status"]
            self.data = jload(row["data"])
            g._dt_nums = self.nums = RN.unsnap(self.data.get("nums"))        # с какими числами начали, с такими и закончим
            if self.status in ("plan", "rolls"):
                self.data["from"] = world_time(self.cid)        # часы могли перевести, пока отряд выбирал
            self.eq, self.names = equipment(), P.index()
            self.picks = picks(self.id)
            crowd = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (self.cid,), everyone=True)}
            self.chars = [crowd[i] for i in self.picks if i in crowd]
            self.h = {ch["id"]: person(ch) for ch in self.chars}
            if self.status in ("plan", "rolls"):
                self.team()
            self.night = None if self.data.get("from") is None else self.data["from"] // wcal.DAY      # первая ночь простоя — ближайшая

        def ch(self, chid):
            return next((c for c in self.chars if c["id"] == chid), None) or abort(404)

        def crew(self, chid, x):
            """Кто помогает с этой вещью: [(id героя, его занятие)]."""
            return [(i, y) for i in self.h for y in self.picks[i]["acts"] if y.get("of") == [chid, x["u"]]]

        def host(self, y):
            """Занятие, которому помогает y, или None: его уже убрали."""
            i, u = y["of"]
            return next((x for x in self.picks[i]["acts"] if x["u"] == u and x["id"] == "craft" and not x.get("of")), None) if i in self.h else None

        def team(self):
            """Общий счёт дней: у того, кто начал, — сколько добавили помощники, у помощников — сколько сделано всеми."""
            for i in self.h:
                for x in self.picks[i]["acts"]:
                    if x["id"] != "craft" or x.get("of") or x.get("out"):
                        continue
                    crew = self.crew(i, x)
                    x.pop("plus", None)
                    if crew:
                        x["plus"] = sum(y["days"] for _, y in crew)
                    for _, y in crew:
                        y.update(all=R.total_days(self.h[i], x, self.eq), sum=(x.get("done") or 0) + x["days"] + x["plus"])

        def wants(self, rows):
            """Сколько дней каждый может отдать вещи: сколько отвёл, но не больше свободных."""
            return [min(y.get("want", y["days"]), y["days"] + self.free(i)) for i, y in rows]

        def offers(self, chid):
            """С какими вещами отряда герой может помочь: владеет инструментом, есть место и свободный день, и вместе выйдет быстрее."""
            me, out = self.ch(chid), []
            free = self.free(chid)
            if self.status != "plan" or me["veiled"] or free < 1 or len(self.picks[chid]["acts"]) >= R.MAX_ACTS:       # тайный герой помощью выдал бы себя
                return out
            for ch in self.chars:
                i = ch["id"]
                if i == chid or ch["veiled"]:
                    continue
                for x in self.picks[i]["acts"]:
                    crew = self.crew(i, x) if R.team_max(x) > 1 else []
                    n = len(crew) + 1
                    if n >= R.team_max(x) or any(k == chid for k, _ in crew) or not R.can_help(self.h[chid], x, self.eq):
                        continue
                    left, rows = R.total_days(self.h[i], x, self.eq) - x["done"], self.wants([(i, x)] + crew)
                    want = min(free, rows[0])
                    was, new = R.share(left, rows), R.share(left, rows + [want])
                    if sum(was) >= left and new[0] >= was[0]:
                        continue
                    lab = R.label(x, self.eq, self.names)
                    out.append({"host": i, "u": x["u"], "key": f"{i}-{x['u']}-{lab}", "names": [ch["name"]] + [self.ch(k)["name"] for k, _ in crew], "item": R.low(lab), "lab": lab, "p": x["p"],
                                "want": want, "days": new[-1], "span": -(-left // n), "with": -(-left // (n + 1)), "n": n, "max": R.team_max(x), "begun": bool(x["done"]),
                                "mat": R.cost(self.h[i], x, self.eq), "no": f"{i}-{x['u']}-{lab}" in (self.picks[chid].get("no") or [])})
            return out

        def used(self, chid):
            return sum(x["days"] for x in self.picks[chid]["acts"])

        def free(self, chid):
            return self.days - self.used(chid)

        def paid(self, chid):
            """Сколько первых ночей уже оплачено «Ночлегом»: одна ночь — одна оплата."""
            m = self.h[chid]["lodging"]
            return max(0, min(self.days, m["night"] - self.night + 1)) if m and self.night is not None and m["night"] - m["n"] < self.night else 0

        def raw_bill(self, chid, guests=()):
            return R.bill(self.h[chid], self.picks[chid], self.eq, self.names, bool(self.data.get("waive")), self.paid(chid), guests)

        def guests(self, chid, ok=True):
            """За кого доплачивает этот герой (ok) или кто его просит: [(id, имя, сколько)]."""
            out = []
            for ch in self.chars:
                d = self.picks[ch["id"]]
                if d.get("payer") == chid and bool(d.get("payok")) == ok:
                    cp = self.raw_bill(ch["id"])["short"]
                    if cp:
                        out.append((ch["id"], ch["name"], cp))
            return out

        def bill(self, chid):
            d = self.picks[chid]
            if self.status == "done" and d.get("end"):
                return d["end"]
            b = self.raw_bill(chid, [(n, cp) for _, n, cp in self.guests(chid)])
            b["was"] = self.h[chid]["cp"]
            if b["short"] and d.get("payer") and d.get("payok"):
                b["lines"].append((f"Доплачивает другой герой: {self.ch(d['payer'])['name']}", b["short"]))
                b["help"], b["short"] = b["short"], 0
            return b

        def names_waiting(self):
            """Кто ещё не готов перейти к броскам: не выбрал или не хватает монет."""
            return [ch["name"] for ch in self.chars if not self.picks[ch["id"]].get("ready") or self.bill(ch["id"])["short"]]

        def unrolled(self, chid):
            return [x for x in self.picks[chid]["acts"] if not x.get("out") and not R.rolled(self.h[chid], x)]

        def open_acts(self, chid):
            return [x for x in self.picks[chid]["acts"] if not x.get("out")]

        def now(self):
            """Чья очередь бросать: кого назвал Мастер или первый, у кого остались броски. None — все бросили."""
            if self.status != "rolls":
                return None
            left = [ch["id"] for ch in self.chars if self.unrolled(ch["id"])]
            return self.data.get("now") if self.data.get("now") in left else left[0] if left else None

        def comps(self, state="gm"):
            return [(ch, x) for ch in self.chars for x in self.picks[ch["id"]]["acts"] if x.get("cst") == state]

    def settle(t, chid, x):
        """Всё вписано — считаем итог; осложнение сначала уходит Мастеру."""
        h = t.h[chid]
        if x.get("out") or not R.ready(h, x):
            return
        x["out"] = R.resolve(h, x, t.eq, t.names)
        x["at"] = a.now()
        x["cst"] = "gm" if (R.comp_roll(x) or x["out"].get("comp")) and R.went_wrong(x) else ""

    def first_life(h, days):
        level = (h["lodging"] or {}).get("level")
        return R.fit_life([{"l": level if level in R.LIFE_KEYS else "modest"}], days)

    def just_live(t, chid):
        """«Просто живёт»: решил Мастер."""
        d = t.picks[chid]
        d.update(acts=[], life=d.get("life") or first_life(t.h[chid], t.days), ready=True, by_gm=True)

    # ------------------------------------------------------------------ действия героя
    def next_u(d):
        return max([x["u"] for x in d["acts"]] + [0]) + 1

    def find(d, u):
        return next((x for x in d["acts"] if str(x["u"]) == str(u)), None) or abort(404)

    def params(f):
        return {k[2:]: v for k, v in f.items() if k.startswith("p_")}

    def draft(t, chid, f):
        """Занятие из формы: новое или продолжение начатого."""
        h, free = t.h[chid], t.free(chid)
        work = next((w for w in h["works"] if str(w["id"]) == f.get("work")), None)
        if f.get("work"):
            if work is None or any(x.get("work") == work["id"] for x in t.picks[chid]["acts"]):
                raise Stop("Этого дела уже нет в списке начатых.")
            x = {"id": work["a"], "mode": work["mode"], "p": dict(work["p"]), "done": work["done"], "work": work["id"], "secret": f.get("secret") == "1"
                 if "secret" in f or f.get("sent") else work["secret"]}
            if work["a"] in ("craft", "scroll", "train"):
                x["lab"] = work["n"]
            if work.get("cal") is not None:
                x["cal"] = work["cal"]
            x["all"] = work["all"]              # начатое помнит свой срок, даже если числа кампании сменились
            return R.fit_days(h, x, t.eq, free, f.get("days"))
        if f.get("act") not in R.BY:
            raise Stop("Такого занятия нет.")
        if not R.allowed(f["act"]):
            raise Stop("Этого занятия в кампании нет.")
        secret = f.get("secret") == "1" if f.get("sent") else None
        return R.make(h, f["act"], f.get("mode"), params(f), t.eq, t.names, free, f.get("days"), secret)

    def check_new(t, chid, x):
        h, free = t.h[chid], t.free(chid)
        why = "" if x.get("work") else R.why_not(h, x["id"], free)
        if why:
            raise Stop(why + ".")
        if x["days"] > free or free < 1:
            raise Stop(f"Нужно {R.days_text(x['days'])}, свободно {free}.")
        if x["id"] == "train" and not x["p"].get("what"):
            raise Stop("Выберите, чему учится герой.")
        if x["id"] == "craft" and x["p"].get("kind") in ("own", "magic") and not x["p"].get("name"):
            raise Stop("Впишите название вещи.")

    def hero_plan(t, chid, op, f, admin):
        d, h = t.picks[chid], t.h[chid]
        if op in ("life", "add", "del") and d.get("ready") and not admin:
            raise Stop("Выбор уже сделан. Чтобы поменять его, нажмите «Изменить».")
        if op == "life":
            try:
                raw = json.loads(f.get("life") or "[]")
            except ValueError:
                raw = []
            d["life"] = R.fit_life(raw if isinstance(raw, list) else [], t.days)
        elif op == "add":
            x = draft(t, chid, f)
            check_new(t, chid, x)
            if len(d["acts"]) >= R.MAX_ACTS:
                raise Stop("Больше занятий в один простой не поместится.")
            d["acts"].append(dict(x, u=next_u(d), **({"want": x["days"]} if x["id"] == "craft" else {})))
        elif op == "join":
            join(t, chid, f)
        elif op == "nohelp":        # «Нет»: карточка сворачивается в строку, строка разворачивает её обратно
            key, no = next((o["key"] for o in t.offers(chid) if f"{o['host']}-{o['u']}" == f"{f.get('v')}-{f.get('u')}"), None), d.get("no") or []
            if key:
                d["no"] = [k for k in no if k != key] if key in no else (no + [key])[-40:]
        elif op == "del":
            d["acts"].remove(find(d, f.get("u")))
        elif op == "ready":
            d.update(ready=True, by_gm=admin and t.ch(chid)["owner_id"] != a.current_user()["id"])
        elif op == "unready":
            d.update(ready=False, by_gm=False)
        elif op == "cheaper":
            rows = R.cheaper(d["life"], t.days - t.paid(chid), h["cp"] - sum(R.cost(h, x, t.eq) for x in d["acts"]) - sum(cp for *_, cp in t.guests(chid)))
            if rows is None:
                raise Stop("Дешевле уже некуда: не хватает на занятия.")
            d.update(life=R.fit_life(rows, t.days), payer=None, payok=False)
        elif op == "payer":
            who = R.int_in(f.get("v"), 0, 10 ** 9, 0)
            if not who:
                d.update(payer=None, payok=False)
            else:
                if who == chid or who not in t.picks or t.ch(who)["unknown"] or t.ch(chid)["veiled"] and not admin or t.picks[who].get("payer") \
                        or t.guests(chid) or t.guests(chid, ok=False):
                    raise Stop("Этот герой доплатить не может.")
                mine = t.ch(who)["owner_id"] == a.current_user()["id"]
                if (admin or mine) and t.bill(who)["left"] - t.bill(who)["gain"] < t.raw_bill(chid)["short"]:
                    raise Stop(f"{t.ch(who)['name']}: столько монет не останется.")
                d.update(payer=who, payok=admin or mine)
        elif op == "guest":         # владелец кошелька отвечает на просьбу
            other = R.int_in(f.get("guest"), 0, 10 ** 9, 0)
            if t.picks.get(other, {}).get("payer") != chid:
                raise Stop("Просьбу уже отозвали.")
            yes = f.get("v") == "1"
            if yes and t.bill(chid)["left"] - t.bill(chid)["gain"] < t.raw_bill(other)["short"]:
                raise Stop("Столько монет не останется.")
            t.picks[other].update(payer=chid if yes else None, payok=yes)
            save_pick(t.id, other, t.picks[other])
        elif op == "free" and admin:
            d.update(free=f.get("v") == "1", payer=None, payok=False)
        elif op == "simple" and admin:
            just_live(t, chid)
        elif op == "rework" and admin:
            rework(t, chid, f.get("work"))
        else:
            raise Stop("Неизвестная команда.")

    def join(t, chid, f):
        """«Присоединиться» к чужому ремеслу."""
        i, u, d = R.int_in(f.get("v"), 0, 10 ** 9, 0), f.get("u"), t.picks[chid]
        o = next((o for o in t.offers(chid) if o["host"] == i and str(o["u"]) == str(u)), None)
        if o is None:
            x = next((x for x in t.picks[i]["acts"] if str(x["u"]) == str(u)), None) if i in t.h else None
            if x is None or x["id"] != "craft" or x.get("secret") or t.ch(i)["veiled"]:
                raise Stop("Этого дела уже нет.")
            if any(k == chid for k, _ in t.crew(i, x)):
                raise Stop("Герой уже помогает.")
            if len(t.crew(i, x)) + 1 >= R.team_max(x):
                raise Stop("Мест больше нет.")
            raise Stop("Свободных дней не осталось." if t.free(chid) < 1 else "Помочь с этой вещью не получится.")
        d["acts"].append({"id": "craft", "mode": "", "p": dict(o["p"]), "done": 0, "secret": False, "lab": o["lab"], "days": o["days"], "want": o["want"], "of": [i, o["u"]], "u": next_u(d)})
        d["no"] = [k for k in d.get("no") or [] if k != o["key"]]

    def tell(t, chid, text):
        """Уведомление владельцу героя, если изменил не он сам."""
        ch = t.ch(chid)
        if ch["owner_id"] and ch["owner_id"] != a.current_user()["id"]:
            get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                             (ch["owner_id"], f"Простой. {ch['name']}, {text}"[:400], url_for("downtime", cid=t.cid, hero=chid), a.now()))

    def crews(t):
        """Кто с кем и по сколько дней — чтобы сказать людям, что изменилось: {(герой, номер): (вещь, дни, {помощник: дни})}."""
        return {(i, x["u"]): (R.low(R.label(x, t.eq, t.names)), x["days"], {k: y["days"] for k, y in t.crew(i, x)})
                for i in t.h for x in t.picks[i]["acts"] if x["id"] == "craft" and not x.get("of")}

    def retune(t, was=None):
        """План изменился — сроки общих вещей сходятся заново. Строки других героев сохраняет сам; was — что было (crews), тогда и уведомления."""
        old = {i: dumps(d) for i, d in t.picks.items()}
        for i in t.h:
            for y in [y for y in t.picks[i]["acts"] if y.get("of") and t.host(y) is None]:
                t.picks[i]["acts"].remove(y)
                if was is not None:
                    tell(t, i, f"{R.low(y['lab'])}: помогать больше не нужно, эти дни свободны.")
        for _ in range(3):              # освободившиеся дни одной вещи могут пригодиться другой
            moved = False
            for i in t.h:
                for x in t.picks[i]["acts"]:
                    if x["id"] != "craft" or x.get("of"):
                        continue
                    x.setdefault("want", x["days"])
                    rows = [(i, x)] + t.crew(i, x)
                    for (_, y), n in zip(rows, R.share(R.total_days(t.h[i], x, t.eq) - x["done"], t.wants(rows))):
                        moved, y["days"] = moved or y["days"] != n, n
            if not moved:
                break
        t.team()
        for i, d in t.picks.items():
            if dumps(d) != old[i]:
                save_pick(t.id, i, d)
        for (i, u), (item, days, crew) in crews(t).items() if was is not None else ():
            if (i, u) not in was:
                continue
            _, days0, crew0 = was[i, u]
            now_ = "" if days == days0 else f" Теперь {R.days_text(days)} вместо {days0}."
            for k in crew.keys() - crew0.keys():
                tell(t, i, f"{item}: помогает {t.ch(k)['name']}.{now_}")
            for k in crew0.keys() - crew.keys():
                tell(t, i, f"{item}: {t.ch(k)['name']} больше не помогает.{now_}")
            for k in crew.keys() & crew0.keys():
                if crew[k] != crew0[k]:
                    tell(t, k, f"{item}: теперь {R.days_text(crew[k])} вместо {crew0[k]}.")

    def fresh_all(t, chid, w):
        """Каким был бы срок начатого дела по числам этого простоя; учёба — ещё и цена дня. Для «Пересчитать»."""
        h, p = t.h[chid], {k: v for k, v in w["p"].items() if k not in ("all", "rate")}
        if w["a"] == "train":
            p.update(all=R.train_days(h), rate=round(R.N("train_gp") * R.GP / R.N("week")))
        return max(w["done"] + 1, R.total_days(h, {"id": w["a"], "mode": w["mode"], "p": p}, t.eq) or 1), p

    def rework(t, chid, wid):
        """Начатое дело — по новым числам: Мастер нажал «Пересчитать»."""
        if any(str(x.get("work")) == str(wid) for x in t.picks[chid]["acts"]):
            raise Stop("Сначала уберите это дело из занятий.")
        snap, st = a.Snapshot(), a.load_char_state(chid)
        w = next((w for w in st["works"] if str(w["id"]) == str(wid)), None)
        if w is None:
            raise Stop("Этого дела уже нет в списке начатых.")
        snap.char(chid)
        was = w["all"]
        w["all"], w["p"] = fresh_all(t, chid, w)
        a.save_char_state(chid, st)
        a.log_event(t.cid, f"{t.ch(chid)['name']}, начатое дело «{w['n']}»: срок {R.days_text(w['all'])}, был {R.days_text(was)}", kind="info", gm_only=True, undo=snap.dump())

    def hero_rolls(t, chid, op, f, admin):
        d, h = t.picks[chid], t.h[chid]
        x = find(d, f.get("u"))
        if op == "roll":
            if x.get("out") or R.rolled(h, x):
                raise Stop("Эти броски уже записаны.")
            if not admin and t.now() != chid:
                raise Stop("Сейчас бросает другой герой." if t.now() else "Все броски уже записаны.")
            r = {}
            for q in R.rolls(h, x):
                for key, die in ((q["k"], 20), (q["k"] + "x", q["die"])):
                    if die:
                        v = f.get("r_" + key, type=int)
                        if v is None or not 1 <= v <= die:
                            raise Stop(f"{q['t']}: впишите число от 1 до {die}.")
                        r[key] = v
            if R.comp_roll(x):
                v = f.get("comp", type=int)
                if v is None or not 1 <= v <= 10:
                    raise Stop("Осложнение: впишите число от 1 до 10.")
                x["comp"] = v
            x["r"] = r
        elif not admin:
            abort(403)
        elif op == "dcs":
            vals = [f.get(f"dc{i}", type=int) for i in range(len(R.rolls(h, x)))]
            if any(v is None or not 2 <= v <= 20 for v in vals):
                raise Stop("Впишите сумму 2к10: от 2 до 20.")
            x["dcs"] = vals
        elif op == "redo":
            for k in ("r", "comp", "out", "at", "cst", "ct", "note"):
                x.pop(k, None)
            t.data["now"] = chid
            save_row(t.row, t.data)
            return
        elif op == "comp":
            text = " ".join((f.get("text") or "").split())[:360]
            state = f.get("v") if f.get("v") in ("shown", "later", "drop") else "gm"
            if state in ("shown", "later") and not text:
                raise Stop("Впишите, что случилось, или выберите строку из таблицы.")
            x.update(cst=state, ct=text)
        elif op == "note":
            x["note"] = " ".join((f.get("text") or "").split())[:300]
        else:
            raise Stop("Неизвестная команда.")
        settle(t, chid, x)

    @app.route("/downtime/<int:did>/hero/<int:chid>", methods=["POST"])
    @a.login_required
    def downtime_hero(did, chid):
        """Одно действие с выбором или бросками героя: op — что сделать. Игрок — со своим героем, Мастер — с любым."""
        get_db().execute("BEGIN IMMEDIATE")         # последнее место за общей вещью достаётся одному
        t = Table(row_of(did))
        a.get_campaign(t.cid)
        ch, admin, op = t.ch(chid), a.is_admin(), request.form.get("op", "")
        if chid not in t.picks or a.is_spectator() or not a.can_edit(ch):
            abort(403)
        try:
            if t.status == "plan":
                was = crews(t)
                hero_plan(t, chid, op, request.form, admin)
                retune(t, was)
            elif t.status == "rolls":
                hero_rolls(t, chid, op, request.form, admin)
            else:
                raise Stop("Этот простой уже закончен.")
        except Stop as e:
            return {"ok": False, "error": str(e)}, 400
        save_pick(did, chid, t.picks[chid])
        a.bump(t.cid)
        get_db().commit()
        return {"ok": True}

    @app.route("/downtime/<int:did>/hero/<int:chid>/form")
    @a.login_required
    def downtime_form(did, chid):
        """Окно «Чем заняться»: список занятий (без act) или поля одного занятия с ценой, сроком и бросками."""
        t = Table(row_of(did))
        a.get_campaign(t.cid)
        ch = t.ch(chid)
        if a.is_spectator() or not a.can_edit(ch) or t.status != "plan":
            abort(403)
        free, h, f = t.free(chid), t.h[chid], request.args
        if not f.get("act") and not f.get("work"):
            groups = [(title, [dict(x, why=R.why_not(h, x["id"], free)) for x in R.acts() if x["g"] == key and R.allowed(x["id"])]) for key, title in R.GROUPS]
            return render_template("_downtime_form.html", t=t, ch=ch, free=free, groups=groups, x=None, R=R)
        try:
            x = draft(t, chid, f)
        except Stop as e:
            return render_template("_downtime_form.html", t=t, ch=ch, free=free, groups=[], x=None, error=str(e), R=R)
        d, all_ = R.BY[x["id"]], R.total_days(h, x, t.eq)
        fs = [] if x.get("work") else R.fields(h, x, t.eq, t.names)
        most = max(1, min(free, all_ - x["done"]) if all_ else free)
        return render_template("_downtime_form.html", t=t, ch=ch, free=free, x=x, d=d, fields=fs, all=all_, most=most, flex=R.flex(x), title=R.label(x, t.eq, t.names) if x.get("work") else d["n"],
                               cost=R.cost(h, x, t.eq), rolls=R.rolls(h, x), need=R.need_text(h, x, t.eq), lacks=R.lacks(h, x, t.eq), comp=R.comp_roll(x), R=R)

    # ------------------------------------------------------------------ Мастер: объявить, к броскам, прервать, завершить
    def day_events(cid, start, days, gm):
        """Отметки календаря, которые наступят за эти дни: [{"day", "date", "t", "gm"}] (day — какой по счёту день простоя)."""
        if start is None:
            return []
        cfg, first = a.cal_cfg(cid), start // wcal.DAY
        return [{"day": r["day"] - first, "date": wcal.date_text(r["day"] * wcal.DAY, cfg, year=False), "t": r["title"], "gm": bool(r["gm_only"])}
                for r in get_db().execute("SELECT * FROM calendar_events WHERE campaign_id = ? AND day > ? AND day <= ?" + ("" if gm else " AND gm_only = 0")
                                          + " ORDER BY day, id", (cid, first, first + days))]

    def when(cid, start, days, gm=True):
        if start is None:
            return None
        cfg = a.cal_cfg(cid)
        return {"from": wcal.date_text(start, cfg, year=False), "to": wcal.date_text(start + days * wcal.DAY, cfg, year=False), "events": day_events(cid, start, days, gm)}

    @app.route("/campaign/<int:cid>/downtime/when")
    @a.admin_required
    def downtime_when(cid):
        """Окно «Простой»: когда закончится и что за эти дни в календаре."""
        a.get_campaign(cid)
        return render_template("_downtime_when.html", w=when(cid, world_time(cid), R.int_in(request.args.get("days"), 1, R.MAX_DAYS, 7)))

    def start(cid, f):
        db = get_db()
        if current(cid):
            raise Stop("Простой уже идёт. Сначала завершите или отмените его.")
        crowd = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"}
        ids = [i for i in dict.fromkeys(f.getlist("pc", type=int)) if i in crowd]
        if not ids:
            raise Stop("Отметьте хотя бы одного героя.")
        if db.execute("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)).fetchone():
            raise Stop("Сейчас идёт бой. Сначала завершите его.")
        if db.execute("SELECT 1 FROM rests WHERE campaign_id = ? AND status = 'open'", (cid,)).fetchone():
            raise Stop("Сейчас идёт отдых. Сначала завершите его.")
        days = R.int_in(f.get("days"), 1, R.MAX_DAYS, 7)
        g._dt_nums = nums = a.campaign_rules(cid)["nums"]
        place = " ".join((f.get("place") or "").split())[:100]
        did = db.execute("INSERT INTO downtimes (campaign_id, days, place, data, created_at) VALUES (?, ?, ?, ?, ?)",
                         (cid, days, place, dumps({"from": world_time(cid), "waive": f.get("waive") == "1", "full": days, "nums": RN.snap(nums)}), a.now())).lastrowid
        for i in ids:
            db.execute("INSERT INTO downtime_heroes (downtime_id, character_id, data) VALUES (?, ?, ?)",
                       (did, i, dumps({"life": first_life(person(crowd[i]), days), "acts": [], "ready": False})))
        a.log_event(cid, f"⏳ Простой: {R.days_text(days)}" + (f", {place}" if place else ""), kind="rest")

    def to_rolls(t):
        if t.names_waiting():
            raise Stop("Осталось решить: " + ", ".join(t.names_waiting()) + ".")
        retune(t)
        for ch in t.chars:
            for x in t.picks[ch["id"]]["acts"]:
                settle(t, ch["id"], x)
            save_pick(t.id, ch["id"], t.picks[ch["id"]])
        save_row(t.row, t.data, status="rolls")

    def cut(t, days):
        """Прервать: дни считаются, начатое сохраняется. Кто не выбрал — просто жил."""
        if not 1 <= days < t.days:
            raise Stop(f"Впишите, сколько дней прошло: от 1 до {t.days - 1}.")
        for ch in t.chars:
            d = t.picks[ch["id"]]
            if not d.get("ready"):
                just_live(t, ch["id"])
            left, life, acts = days, [], []
            for s in d["life"]:
                n = min(left, s["d"])
                if n:
                    life.append(dict(s, d=n))
                left -= n
            left = days
            for x in d["acts"]:
                n = min(left, x["days"])
                left -= n
                if not n:
                    continue
                if n < x["days"]:
                    for k in ("r", "comp", "out", "at", "cst", "ct", "note"):
                        x.pop(k, None)
                    x.update(days=n, part=not R.flex(x))
                acts.append(x)
            d.update(life=life, acts=acts)
        for i in t.h:               # помогали, только пока работал тот, кто начал
            for y in [y for y in t.picks[i]["acts"] if y.get("of")]:
                x = t.host(y)
                if x is None:
                    t.picks[i]["acts"].remove(y)
                else:
                    y["days"] = min(y["days"], x["days"])
        t.team()
        t.days = days
        t.data.update(cut=True)
        for ch in t.chars:          # монет не хватило, а решать уже поздно: жизнь этих дней — бесплатно
            if t.bill(ch["id"])["short"]:
                t.picks[ch["id"]]["free"] = True
        for ch in t.chars:
            for x in t.picks[ch["id"]]["acts"]:
                settle(t, ch["id"], x)
            save_pick(t.id, ch["id"], t.picks[ch["id"]])
        save_row(t.row, t.data, status="rolls", days=days)
        a.log_event(t.cid, f"⏳ Простой прерван: {wcal.passed(R.days_text(days))}", kind="rest")

    # ------------------------------------------------------------------ завершить: одна запись, один снимок
    def add_item(ch, snap, name, kind, qty, weight, data):
        """Вещь в сумку: прибавка к такой же или новая строка."""
        db = get_db()
        same = next((i for i in a.load_items(ch["id"]) if packs._mergeable(i, data.get("srd"), name, kind)), None) if data.get("srd") else None
        if same:
            snap.item(same["id"])
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (qty, same["id"]))
            return
        top = db.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0]
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                         (ch["id"], name, kind, qty, weight, dumps(data), top, a.now())).lastrowid
        snap._add(f"item:{iid}", None)

    def give(t, ch, x, snap):
        """Готовая вещь или свиток — в сумку."""
        p = x["p"]
        if x["id"] == "scroll":
            form = inventory.catalog_form(inventory.GEAR[f"spell-scroll-{p.get('lvl', 1)}"]["name"])
            form.update(name=f"Свиток заклинания: {p.get('n')}", notes=(form.get("notes") or "")[:1100])
        elif p.get("kind") in ("own", "magic"):
            rar = next((n for k, n in R.RARITY if k == p.get("rar")), "")
            form = {"name": p.get("name") or "Своя вещь", "kind": "consumable" if p.get("cons") else "gear", "qty": str(p.get("qty") or 1),
                    "magic": "1" if p["kind"] == "magic" else "", "notes": f"Сделано в простое. {rar + ' магическая вещь.' if p['kind'] == 'magic' else ''}".strip()}
        else:
            it = R.good(t.eq, p.get("item"))
            if it is None:          # вещь успели убрать из справочника
                form = {"name": R.label(x, t.eq, t.names), "kind": "gear", "qty": "1"}
            else:
                form = dict(inventory.catalog_form(it["n"]), qty=str(it["per"] * int(p.get("qty") or 1)))
        add_item(ch, snap, *inventory.clean_item(MultiDict(form)))

    def teach(ch, ident, snap):
        """Выученный язык или инструмент — в лист, с версией листа."""
        db = get_db()
        raw = db.execute("SELECT * FROM characters WHERE id = ?", (ch["id"],)).fetchone()
        cur = a.dnd_data.split_prepared(jload(raw["data"]))
        if ident in (cur.get("proficiency_ids") or []):
            return
        snap.data(ch["id"])
        cur["proficiency_ids"] = [*(cur.get("proficiency_ids") or []), ident]
        blob = dumps(a.clean_character_data(cur))
        db.execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?", (blob, a.now(), a.current_user()["id"], ch["id"]))
        a.add_character_revision(db, ch["id"], raw["name"], raw["campaign_id"], raw["owner_id"], blob, note="Обучение в простое")

    def rest_fully(ch, st, days, notes, snap):
        """Дни покоя: полный отдых, за каждый день −1 истощение, кости хитов, заряды предметов. Возвращает состояние до отдыха."""
        ctx = a.char_ctx(ch)
        if a.tracker.current_hp(st, ctx) == 0:
            st["hp"], st["death"] = 1, {"s": 0, "f": 0}
            a.tracker._remove_condition(st, "unconscious")
        lines, old = [], copy.deepcopy(st)
        a.tracker.long_rest(st, ctx, lines, minutes=days * wcal.DAY)
        if not any(m.get("noexh") for m in st["marks"]):          # истощение от болезни отдых не снимает (turntables/diseases.py)
            st["exhaustion"] = max(0, st["exhaustion"] - (days - 1))
        if days > 1:
            st["hd_used"] = 0
            for k in ("hd_used_by", "hd_back"):
                st.pop(k, None)
        notes += [ln for ln in lines if not ln.startswith(f"{ch['name']}: долгий отдых")]
        for i in a.load_items(ch["id"]):
            d = i["data"]
            miss = int(d.get("charges_max") or 0) - int(d.get("charges") or 0)
            full = d.get("recharge") and d.get("recharge_when") in ("long", "dawn") and 0 < miss <= days       # каждый рассвет возвращает хотя бы один
            if full or d.get("used"):                    # и «раз в день» снова можно
                snap.item(i["id"])
                d.update({"charges": d["charges_max"]} if full else {}, **({"used": []} if d.get("used") else {}))
                get_db().execute("UPDATE items SET data = ? WHERE id = ?", (dumps(d), i["id"]))
            if d.get("lit"):
                snap.item(i["id"])
        return old

    def rested(t, olds, snap):
        """«Что дал отдых» (turntables/rest_day.py): одно окно на героя за весь простой — итоги, что вернулось и выбор на сегодня.
        olds — {герой: состояние до отдыха}. Возвращает героев, у которых окно открылось."""
        db, more = get_db(), {}
        rid = db.execute("INSERT INTO rests (campaign_id, kind, status, created_at, closed_at) VALUES (?, 'long', 'closed', ?, ?)", (t.cid, a.now(), a.now())).lastrowid
        snap._add(f"row:rests:{rid}", None)
        for i in olds:
            d = t.picks[i]
            end = d["end"]
            res = [{"i": R.BY[x["id"]]["ic"], "n": R.BY[x["id"]]["n"], "s": x["out"]["t"]} for x in d["acts"]]
            if end["was"] != end["left"] or end["debt"]:
                res.append({"i": "u-coins", "n": "Монеты", "s": f"{R.money(end['was'])} → {R.money(end['left'])}" + (f", долг {R.money(end['debt'])}" if end["debt"] else "")})
            more[i] = {"days": R.days_text(t.days), "res": res}
        nights = [(a.get_character(i), old, a.load_char_state(i), 1) for i, old in olds.items()]      # лист заново: за эти дни могли выучить новое
        return a.rest_day_open(db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone(), nights, None, snap, more)

    def keep_works(h, d, days_done):
        """Начатые дела героя после простоя: законченное убрано, новое и продолженное — с новым счётом дней."""
        works, top = [dict(w) for w in h["works"]], max([w["id"] for w in h["works"]] + [0])
        for x in d["acts"]:
            old = next((w for w in works if w["id"] == x.get("work")), None)
            if x["out"].get("keep"):
                done, cal = x["done"] + x["days"] + (x.get("plus") or 0), (x["cal"] if x.get("cal") is not None else x["done"]) + x["days"]
                if old:
                    old.update(done=done, cal=cal)
                else:
                    top += 1
                    works.append({"id": top, "a": x["id"], "n": days_done["label"](x), "done": done, "cal": cal, "all": days_done["all"](x),
                                  "mode": x["mode"], "p": x["p"], "secret": bool(x.get("secret"))})
            elif old:
                works.remove(old)
        return R.clean_works(works)

    def finish(t):
        """Простой закончен: монеты, отдых, вещи, владения, начатые дела, часы мира — и одна запись в логе."""
        if t.status != "rolls":
            raise Stop("Сначала перейдите к броскам.")
        wait = [ch["name"] for ch in t.chars if t.open_acts(ch["id"])]
        if wait:
            raise Stop("Ещё не всё вписано: " + ", ".join(wait) + ".")
        if t.comps():
            raise Stop("Сначала решите осложнение.")
        db, cid, days = get_db(), t.cid, t.days
        bills = {ch["id"]: t.bill(ch["id"]) for ch in t.chars}
        short = [ch["name"] for ch in t.chars if bills[ch["id"]]["short"]]
        if short:
            raise Stop("Не хватает монет: " + ", ".join(short) + ".")
        snap, notes = a.Snapshot().row("downtimes", t.id), []
        for r in db.execute("SELECT id FROM downtime_heroes WHERE downtime_id = ?", (t.id,)).fetchall():
            snap.row("downtime_heroes", r["id"])
        for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True):
            snap.char(ch["id"])
        for r in db.execute("SELECT npc_id FROM npc_state WHERE npc_id IN (SELECT id FROM npcs WHERE campaign_id = ?) AND data LIKE '%\"inj-%'", (cid,)).fetchall():
            snap.npc(r["npc_id"])           # травмы НПС тоже заживают за эти дни
        public, private, healed, olds, wt = [], [], [], {}, world_time(cid)
        for ch in t.chars:
            i, d, h, b = ch["id"], t.picks[ch["id"]], t.h[ch["id"]], bills[ch["id"]]
            st = a.load_char_state(i)
            for x in d["acts"]:
                if x["out"].get("end") and x["id"] in ("craft", "scroll"):
                    give(t, ch, x, snap)
                elif x["out"].get("end") and x["id"] == "train":
                    teach(ch, x["p"].get("what"), snap)
                elif x["out"].get("rec") == "heal":
                    a.rest_heal(ch, x["p"]["what"], st, snap, healed)
            coins = money.pay(st["coins"], b["need"] - b.get("help", 0))
            if coins is None:
                raise Stop(f"{ch['name']}: монет стало меньше, чем нужно. Проверьте кошелёк.")
            for k, v in (("gp", 100), ("sp", 10), ("cp", 1)):
                coins[k] += b["gain"] // v % (10 if v < 100 else 10 ** 9)
            st["coins"] = money.pay(coins, b["fine"])
            olds[i] = rest_fully(ch, st, days, notes, snap)
            for x in d["acts"]:             # сутки преимущества считаются с конца простоя: отдых их не съедает
                if x["out"].get("rec") == "adv":
                    a.rest_edge(ch, x["p"]["what"], x["p"]["whatn"], st, wt if wt is None else wt + days * wcal.DAY)
            st["works"] = keep_works(h, d, {"label": lambda x: R.label(x, t.eq, t.names), "all": lambda x, h=h: R.total_days(h, x, t.eq)})
            if t.night is not None:
                lodging.mark(st, t.night + days - 1, d["life"][-1]["l"], days)
            a.save_char_state(i, st)
            d["end"] = dict(b, left=money.total(st["coins"]))
            save_pick(t.id, i, d)
            public.append((ch, hero_line(t, ch, public=True)))
            private.append((ch, hero_line(t, ch, public=False), d["end"]))
        for fn in a.AFF_REST:           # болезни: утренний спасбросок
            fn(cid, t.chars, snap)
        if wt is not None:
            snap.wtime(cid)
            new = wt + days * wcal.DAY
            db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (new, cid))
            g.clock_skip, g.clock_snap, g.clock_notes = {ch["id"] for ch in t.chars}, snap, []       # эти герои свои дни уже прожили в отдыхе
            a.world_time_moved(cid, wt, new)
            g.pop("clock_snap", None)
            notes += g.pop("clock_notes", [])
        for ch in t.chars:
            if any(x["id"] == "recover" and x["mode"] == "week" and not x["out"].get("keep") for x in t.picks[ch["id"]]["acts"]):
                a.rest_ease(ch, snap)
        shown = rested(t, olds, snap)
        save_row(t.row, t.data, status="done", closed_at=a.now())
        head = f"⏳ Простой {'прерван' if t.data.get('cut') else 'закончен'}: {R.days_text(days)}" + (f", {t.row['place']}" if t.row["place"] else "")
        journal(t, snap, head)
        date = f". Теперь {wcal.date_text(new, a.cal_cfg(cid), year=False)}" if wt is not None else ""
        # итоги — в окне «Что дал отдых»; кому оно не понадобилось — своё уведомление вместо «Мастер изменил — …»: итог и ссылка на него (app.notify_owner: одно на героя за действие)
        for ch, text, _ in private:
            if ch["owner_id"] and ch["owner_id"] != a.current_user()["id"] and ch["id"] not in shown:
                tid = db.execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (ch["owner_id"], f"{head[2:].split(':')[0]}. {ch['name']}: {text}"[:400],
                                                                                                            url_for("downtime", cid=cid), a.now())).lastrowid
                g.setdefault("owner_toasts", {})[(ch["owner_id"], ch["id"])] = ("own", tid)
        a.log_event(cid, [head + date] + [f"{ch['name']}: {text}" for ch, text in public] + notes, kind="rest", undo=snap.dump())
        if healed:
            a.log_event(cid, healed, kind="info", gm_only=True)
        for ch, text, end in private:
            secret = [x for x in t.picks[ch["id"]]["acts"] if x.get("secret")]
            line = f"{ch['name']}: было {R.money(end['was'])}, стало {R.money(end['left'])}" + (f", долг {R.money(end['debt'])}" if end["debt"] else "")
            a.log_event(cid, ([f"{ch['name']}: {text}"] if secret else []) + [line], kind="info", private_to=ch["owner_id"], gm_only=not ch["owner_id"])
        for ch, x in t.comps("later"):
            a.log_event(cid, f"Осложнение на потом. {ch['name']}, {R.BY[x['id']]['n'].lower()}: {x['ct']}", kind="info", gm_only=True)

    def hero_line(t, ch, public):
        """Итоги героя одной строкой. Тайное занятие видит только он сам и Мастер."""
        acts = t.picks[ch["id"]]["acts"]
        out = [x["out"]["t"] if R.BY[x["id"]].get("long") else f"{R.BY[x['id']]['n'].lower()}: {x['out']['t'][:1].lower() + x['out']['t'][1:]}"
               for x in acts if not (public and x.get("secret"))]
        if public and any(x.get("secret") for x in acts):
            out.append("свои дела")
        return "; ".join(out) or "отдых"

    def journal(t, snap, head):
        """Итоги — в ленту журнала отряда; строки уйдут вместе с отменой простоя."""
        def note(text, to=None):
            a.journal_event(t.cid, text, private_to=to)
            snap._add(f"row:journal_events:{get_db().execute('SELECT MAX(id) FROM journal_events').fetchone()[0]}", None)

        for ch in t.chars:
            own = ch["owner_id"] if ch["veiled"] else None
            if ch["veiled"] and not own:
                continue
            note(f"{head[2:]}. {ch['name']}: {hero_line(t, ch, public=True)}", own)
            for x in t.picks[ch["id"]]["acts"]:
                to = ch["owner_id"] if x.get("secret") or own else None
                if x.get("secret") and not to:
                    continue
                if x.get("note"):
                    note(f"{ch['name']}, {R.BY[x['id']]['n'].lower()}: {x['note']}", to)
                if x.get("cst") == "shown":
                    note(f"{ch['name']}, осложнение: {x['ct']}", to)

    @app.route("/campaign/<int:cid>/downtime", methods=["GET", "POST"])
    @a.login_required
    def downtime(cid):
        """Страница простоя. POST (только Мастер): action = start | rolls | back | now | cut | finish | cancel | tvoff | played."""
        c = a.get_campaign(cid)
        if not a.can_see_campaign(cid) or a.is_spectator():
            abort(403)
        if request.method == "GET":
            return page(c)
        if not a.is_admin():
            abort(403)
        f, db, act = request.form, get_db(), request.form.get("action", "")
        fetch = request.headers.get("X-Requested-With") == "fetch"
        here = url_for("downtime", cid=cid)
        try:
            if act == "start":
                start(cid, f)
            elif act == "played":
                d = picks(f.get("did", type=int)).get(f.get("hero", type=int)) or abort(404)
                find(d, f.get("u"))["cst"] = "played"
                save_pick(f.get("did", type=int), f.get("hero", type=int), d)
            elif act == "tvoff":
                row = row_of(f.get("did", type=int))
                save_row(row, dict(jload(row["data"]), tvoff=True))
            else:
                row = current(cid)
                if row is None:
                    raise Stop("Простой уже закончен.")
                t = Table(row)
                if act == "rolls" and t.status == "plan":
                    to_rolls(t)
                elif act == "back" and t.status == "rolls" and not t.data.get("cut") and not any(x.get("r") for d in t.picks.values() for x in d["acts"]):
                    for i, d in t.picks.items():
                        for x in d["acts"]:
                            for k in ("out", "at", "cst"):
                                x.pop(k, None)
                        save_pick(t.id, i, d)
                    save_row(row, t.data, status="plan")
                elif act == "now" and f.get("hero", type=int) in t.picks:
                    save_row(row, dict(t.data, now=f.get("hero", type=int)))
                elif act == "cut":
                    cut(t, f.get("days", type=int) or 0)
                elif act == "finish":
                    finish(t)
                elif act == "cancel":
                    save_row(row, t.data, status="cancelled", closed_at=a.now())
                    a.log_event(cid, "⏳ Простой отменён, в листах ничего не изменилось", kind="rest")
                    here = url_for("party", cid=cid)
                else:
                    raise Stop("Эту команду сейчас выполнить нельзя.")
        except Stop as e:
            db.rollback()
            if fetch:
                return {"ok": False, "error": str(e)}, 400
            flash(str(e), "error")
            return redirect(url_for("party", cid=cid) if act == "start" else here)
        a.bump(cid)
        db.commit()
        return {"ok": True, "url": here} if fetch else redirect(here)

    # ------------------------------------------------------------------ страница
    def act_view(t, chid, x, admin, own=True):
        """Занятие для показа владельцу и Мастеру."""
        h, d = t.h[chid], R.BY[x["id"]]
        rs, out = R.rolls(h, x), x.get("out")
        dcs = R.dcs_of(x, len(rs))
        rows = [{"k": r["k"], "t": r["t"], "b": R.sign(r["b"]), "die": r["die"], "v": (x.get("r") or {}).get(r["k"], ""), "vx": (x.get("r") or {}).get(r["k"] + "x", ""),
                 "total": R.total(x, r) if x.get("r") else None, "dc": dc, "ok": dc is not None and bool(x.get("r")) and R.total(x, r) >= dc} for r, dc in zip(rs, dcs)]
        all_ = R.total_days(h, x, t.eq)
        done = x.get("sum") or 0 if x.get("of") else x.get("done", 0) + x["days"] + (x.get("plus") or 0)
        first = x.get("of") or [chid, x["u"]]
        top = t.host(x) if x.get("of") else x
        crew = [i for i in [first[0]] + [k for k, _ in t.crew(first[0], top)] if i in t.h] if top and x["id"] == "craft" else []
        team = {"names": [t.ch(i)["name"] for i in crew if i != chid], "n": len(crew), "max": max(len(crew), R.team_max(top)),
                "gets": t.ch(first[0])["name"] if x.get("of") else ""} if len(crew) > 1 else None
        return {"team": team, "helps": bool(x.get("of")), "mat": x["id"] == "craft" and not x.get("of"), "u": x["u"], "id": x["id"], "ic": d["ic"], "n": d["n"], "label": R.label(x, t.eq, t.names), "days": x["days"], "cost": R.cost(h, x, t.eq), "secret": bool(x.get("secret")),
                "rolls": rows, "comp": R.comp_roll(x), "comp_v": x.get("comp") or "", "wrong": R.went_wrong(x), "dcs": bool(d.get("dcs")) and not x.get("part"), "dcv": x.get("dcs") or [], "rolled": R.rolled(h, x),
                "out": out, "cst": x.get("cst") or "", "ct": x.get("ct") or "", "note": x.get("note") or "", "table": R.comp_table(x), "part": bool(x.get("part")),
                "asks": bool(out and (out.get("facts") or out.get("who"))), "topic": x["p"].get("topic") or "", "long": all_ and f"{min(done, all_)} из {R.days_text(all_)}" if d.get("long") or x.get("part") or x.get("done") else "",
                "lacks": R.lacks(h, x, t.eq)}

    def reworked(t, chid, w):
        """Срок или цена начатого по числам простоя другие — новый срок; те же — 0."""
        all_, p = fresh_all(t, chid, w)
        return all_ if all_ != w["all"] or w["a"] == "train" and p["rate"] != w["p"].get("rate", 5 * R.GP) else 0

    def hero_view(t, ch, admin):
        i = ch["id"]
        d, h, b = t.picks[i], t.h[i], t.bill(i)
        out = {"ch": ch, "id": i, "d": d, "acts": [act_view(t, i, x, admin) for x in d["acts"]], "free": t.free(i), "bill": b, "cp": h["cp"], "ready": bool(d.get("ready")),
               "life": [dict(s, n=lodging.NAME[s["l"]], cp=R.life_cp(s)) for s in d["life"]], "unrolled": bool(t.unrolled(i)), "open": bool(t.open_acts(i)),
               "mine": ch["owner_id"] == a.current_user()["id"], "by_gm": bool(d.get("by_gm")), "waive": bool(t.data.get("waive") or d.get("free")),
               "works": [], "asked": [], "cheap": None, "rich": [], "payer": "", "offers": t.offers(i)}
        if t.status == "plan":
            out["works"] = [dict(w, ic=R.BY[w["a"]]["ic"], left=w["all"] - w["done"], pct=round(100 * w["done"] / w["all"]), new=reworked(t, i, w) if admin else 0) for w in h["works"]
                            if not any(x.get("work") == w["id"] for x in d["acts"]) and out["free"] >= (1 if R.BY[w["a"]].get("long") else w["all"] - w["done"])]
            out["asked"] = [{"id": g_, "n": n, "cp": cp} for g_, n, cp in t.guests(i, ok=False)]
            if d.get("payer") and not d.get("payok"):
                out["payer"] = t.ch(d["payer"])["name"]
            if b["short"]:
                rows = R.cheaper(d["life"], t.days - t.paid(i), h["cp"] - sum(R.cost(h, x, t.eq) for x in d["acts"]) - sum(cp for *_, cp in t.guests(i)))
                out["cheap"] = R.life_words(R.fit_life(rows, t.days)) if rows else None
                for o in t.chars if admin or not ch["veiled"] else []:      # тайный герой просьбой выдал бы себя
                    if o["id"] != i and not o["unknown"] and not t.picks[o["id"]].get("payer") and not t.guests(i) and not t.guests(i, ok=False):
                        ob = t.bill(o["id"])
                        if not admin or ob["left"] - ob["gain"] >= b["short"]:
                            out["rich"].append(o)
        return out

    def ticks(days):
        step = 1 if days <= 14 else 5 if days <= 31 else -(-days // 8)
        return [n if n == 1 or n % step == 0 else "" for n in range(1, days + 1)] if days <= 62 else []

    def later(cid):
        """Отложенные осложнения всех простоев кампании: «сыграет позже» (только Мастеру)."""
        out = []
        for r in get_db().execute("SELECT h.*, ch.name FROM downtime_heroes h JOIN downtimes d ON d.id = h.downtime_id JOIN characters ch ON ch.id = h.character_id"
                                  " WHERE d.campaign_id = ? AND d.status = 'done' AND h.data LIKE '%\"cst\": \"later\"%' ORDER BY h.id DESC", (cid,)):
            out += [{"did": r["downtime_id"], "hero": r["character_id"], "u": x["u"], "n": r["name"], "act": R.BY[x["id"]]["n"], "t": x.get("ct") or ""}
                    for x in jload(r["data"])["acts"] if x.get("cst") == "later" and x["id"] in R.BY]
        return out

    def page(c):
        cid, admin, uid = c["id"], a.is_admin(), a.current_user()["id"]
        row = current(cid) or get_db().execute("SELECT * FROM downtimes WHERE campaign_id = ? AND status = 'done' ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if row is None:
            return render_template("downtime.html", c=c, t=None, later=later(cid) if admin else [])
        t = Table(row)
        mine = [ch for ch in t.chars if ch["owner_id"] == uid] if not admin else t.chars
        want, now = request.args.get("hero", type=int), t.now()
        todo = [ch["id"] for ch in mine if (not t.picks[ch["id"]].get("ready") if t.status == "plan" else now == ch["id"])]
        asks = [] if admin else [ch["id"] for ch in mine if any(not o["no"] for o in t.offers(ch["id"]))]      # кого зовут помочь с ремеслом
        hero = next((ch for ch in mine if ch["id"] == want), None) or (None if admin else next((ch for ids in (todo, asks) for ch in mine if ch["id"] in ids), mine[0] if mine else None))
        ctx = {"c": c, "t": t, "when": when(cid, t.data.get("from"), t.days, admin), "ticks": ticks(t.days), "R": R, "now": now, "now_name": t.ch(now)["name"] if now and not t.ch(now)["unknown"] else "",
               "mine": mine, "todo": todo, "asks": asks, "hero": hero_view(t, hero, admin) if hero else None, "levels": lodging.levels(t.nums),
               "waiting": [ch["name"] for ch in t.chars if not ch["unknown"] and (not t.picks[ch["id"]].get("ready") if t.status == "plan" else t.unrolled(ch["id"]))]}
        if admin:
            last = a.last_undoable(cid)
            ctx.update(heroes=[hero_view(t, ch, True) for ch in t.chars], later=later(cid), blocked=t.names_waiting() if t.status == "plan" else [],
                       comps=[(ch, act_view(t, ch["id"], x, True)) for ch in t.chars for x in t.picks[ch["id"]]["acts"] if x.get("cst")],
                       can_back=t.status == "rolls" and not t.data.get("cut") and not any(x.get("r") for d in t.picks.values() for x in d["acts"]),
                       undo=last is not None and t.status == "done" and f"row:downtimes:{t.id}\"" in last["undo"], tv_on=t.status == "done" and fresh(row, t.data))
        return render_template("downtime.html", **ctx)

    def fresh(row, data):
        """Итог ещё показывают на телевизоре."""
        if data.get("tvoff"):
            return False
        try:
            return (datetime.now() - datetime.strptime(row["closed_at"], TS)).total_seconds() < TV_DONE
        except ValueError:
            return False

    # ------------------------------------------------------------------ «Отряд», /live и телевизор
    def party_view(cid, chars):
        """Кнопка и плашка на «Отряде»: {"active", "place", "wait", "mine"}; Мастеру — и подсказка места с карты."""
        row, admin, uid = current(cid), a.is_admin(), a.current_user()["id"]
        out = {"active": None, "wait": [], "mine": [], "place": "", "when": None, "later": 0}
        if row:
            t = Table(row)
            now = t.now()
            out.update(active=row, days=R.days_text(t.days), place=row["place"], left=t.names_waiting() if admin and t.status == "plan" else [],
                       wait=[ch["name"] for ch in t.chars if not ch["unknown"] and (not t.picks[ch["id"]].get("ready") if t.status == "plan" else t.unrolled(ch["id"]))],
                       comps=len(t.comps()) if admin else 0,
                       mine=[{"ch": ch, "todo": not t.picks[ch["id"]].get("ready") if t.status == "plan" else now == ch["id"]} for ch in t.chars if ch["owner_id"] == uid])
        elif admin:
            out["purse"] = {ch["id"]: money.total(a.load_char_state(ch["id"])["coins"]) for ch in chars}
            where = a.app.jinja_env.globals["lodging_view"](cid, [])["place"]
            out.update(place=where["title"] if where else "", when=when(cid, world_time(cid), 7), later=len(later(cid)))
        return out

    def notices(uid):
        """Окно у игрока: пора выбрать занятия или пора бросать."""
        out = []
        for r in get_db().execute("SELECT d.*, h.character_id FROM downtimes d JOIN downtime_heroes h ON h.downtime_id = d.id JOIN characters ch ON ch.id = h.character_id"
                                  " WHERE d.status IN ('plan', 'rolls') AND ch.owner_id = ? ORDER BY d.id, h.id", (uid,)).fetchall():
            t, i = Table(r), r["character_id"]
            url, name = url_for("downtime", cid=r["campaign_id"]), t.ch(i)["name"]      # без ?hero: на самой странице окно не всплывает (live.js)
            if t.status == "plan" and not t.picks[i].get("ready"):
                out.append({"key": f"dt-{t.id}-{i}-plan", "icon": "⏳", "title": f"Простой: {R.days_text(t.days)}",
                            "text": f"{name}: решите, чем занят и как живёт.", "url": url, "button": "Выбрать"})
            for o in t.offers(i):
                if not o["no"]:
                    out.append({"key": f"dt-{t.id}-{i}-help-{o['host']}-{o['u']}", "icon": "⏳", "title": f"{', '.join(o['names'])} {'мастерит' if o['n'] == 1 else 'мастерят'}: {o['item']}",
                                "text": f"{name}: можно помочь. {'Осталось' if o['begun'] else 'Срок'} {R.days_text(o['span'])}, вместе {o['with']}.", "url": url, "button": "Посмотреть"})
            if t.now() == i:
                out.append({"key": f"dt-{t.id}-{i}-rolls", "icon": "🎲", "title": "Простой: ваши броски", "text": f"{name}: пора бросать кости.", "url": url, "button": "Бросать"})
        return out

    def pub(x):
        return SECRET_TV if x.get("secret") else {"tv": R.BY[x["id"]]["tv"], "place": R.BY[x["id"]]["place"], "ic": R.BY[x["id"]]["ic"]}

    def tv(cid):
        """Телевизор: «Город», броски по очереди и итог. Тайное занятие — только «по своим делам», без проверок и итога."""
        row = get_db().execute("SELECT * FROM downtimes WHERE campaign_id = ? AND status IN ('plan', 'rolls', 'done') ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if row is None or row["status"] == "done" and not fresh(row, jload(row["data"])):
            return None
        t = Table(row)
        w = when(cid, t.data.get("from"), t.days, gm=False)
        chars = [ch for ch in t.chars if not ch["veiled"]]
        face = lambda ch: {"id": ch["id"], "n": ch["name"], "src": url_for("portrait_file", name=ch["portrait"]) if ch["portrait"] else "",      # noqa: E731
                           "mask": ch["portrait_mask"] if (ch["portrait_mask"] or 0) >= 0 and ch["portrait_mask"] is not None else ch["id"] % 40}
        out = {"id": t.id, "stage": t.status, "days": t.days, "span": R.days_text(t.days), "place": row["place"], "cut": bool(t.data.get("cut")), "from": w["from"] if w else "", "to": w["to"] if w else "",
               "camp": a.campaign_title(get_db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()),
               "events": w["events"] if w else [], "ticks": ticks(t.days), "heroes": [], "results": [], "now": None}
        for ch in chars:
            d, ready = t.picks[ch["id"]], bool(t.picks[ch["id"]].get("ready"))
            acts = [dict(pub(x), days=x["days"]) for x in d["acts"]] if ready or t.status != "plan" else []
            out["heroes"].append(dict(face(ch), ready=ready, rolled=not t.unrolled(ch["id"]), acts=acts,
                                      line=acts[0]["tv"] if acts else "просто живёт" if ready or t.status != "plan" else "ещё выбирает", then=f"потом {acts[1]['tv']}" if len(acts) > 1 else ""))
            for x in d["acts"]:
                rs = R.rolls(t.h[ch["id"]], x)
                if x.get("out") and rs and not x.get("secret"):
                    v = act_view(t, ch["id"], x, False)
                    out["results"].append(dict(pub(x), key=f"{ch['id']}-{x['u']}-{x.get('at')}", at=x.get("at") or "", hero=ch["id"], good=x["out"]["good"], t=x["out"]["t"],
                                               slots=[{"t": s["t"], "v": s["total"], "dc": bool(s["dc"]), "ok": s["ok"]} for s in v["rolls"]]))
            if t.status == "done":
                out["heroes"][-1]["end"] = [{"ic": R.BY[x["id"]]["ic"], "t": x["out"]["t"], "good": x["out"]["good"]} for x in d["acts"] if not x.get("secret")] \
                    or [{"ic": "u-home", "t": "Свои дела" if d["acts"] else "Отдых", "good": 0}]
        out["results"].sort(key=lambda r: r["at"])
        now = t.now()
        if now and any(ch["id"] == now for ch in chars):
            x = t.unrolled(now)[0]
            out["now"] = dict(pub(x), hero=now, slots=[] if x.get("secret") else [{"t": r["t"]} for r in R.rolls(t.h[now], x)])
        return out

    a.downtime_notices, a.downtime_tv, a.downtime_current = notices, tv, current
    app.jinja_env.globals.update(downtime_party=party_view)
    app.jinja_env.filters["dt_money"] = R.money
    app.jinja_env.filters["dt_days"] = R.days_text
