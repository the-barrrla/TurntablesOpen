"""Игры в таверне: стол на сайте.

Стол у кампании один и живёт одной строкой tavern_games: всё состояние — JSON в data. Поэтому «Отменить» в логе возвращает и кошельки, и
партию ровно в тот ход. Место за столом (seat) узнаётся по k ("s3"): номер героя или НПС наружу не уходит, иначе он выдал бы тайного героя.

Место: {k, t: pc | npc, ref: номер героя или НПС кампании, id: готовый соперник, name, who, temper, tell, mods, cash — у НПС, on: "" играет |
"-" смотрит | k на кого поставил, net: счёт за вечер, gone: встал посреди партии}. Кошелёк героя здесь не хранится: деньги берутся из
состояния героя (money.py) в той же транзакции, где меняется стол.

Что кому видно, собирает state(): общая часть — tavern_rules.view(), имена, портреты и деньги — здесь. Подключение: install(app) в конце app.py.
"""
import json

from flask import abort, g, render_template, request, url_for

from turntables import money, shop
from turntables import tavern_rules as R
from turntables import tavern_ante, tavern_chess          # после правил: они подключают эти файлы сами

SCHEMA = """
CREATE TABLE IF NOT EXISTS tavern_games (          -- игры в таверне: один стол на кампанию
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL UNIQUE REFERENCES campaigns(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'open',      -- open | closed
    data        TEXT NOT NULL DEFAULT '{}',        -- всё состояние: tavern_rules.new_table()
    created_at  TEXT NOT NULL
);
"""
MAX_SEATS = 10
NOBODY = "Незнакомец"
TURNS = ("bid", "doubt", "call", "raise", "fold", "roll", "stop", "throw", "move", "luck", "hide", "card")      # ход по очереди: принимается только на той же странице партии
TOGETHER = ("dice", "reroll", "push", "save", "swap", "next", "ante", "pick", "peek", "hold", "run", "look", "palm", "hit", "offer", "refuse", "yield", "back")      # делают все сразу: важен только круг
STATIC = {"games": {k: {x: v.get(x) for x in ("n", "ic", "seats", "what", "dice", "rules", "back", "src")} for k, v in R.GAMES.items()},
          "aims": R.AIMS, "out": R.OUT, "cards": tavern_ante.CARDS, "pieces": {k: v[0] for k, v in tavern_chess.PIECES.items()},
          "order": {"games": list(R.GAMES), "tempers": list(R.TEMPERS)},
          "cheats": {k: {"key": v[0], "skill": v[1], "n": v[2], "gives": v[3]} for k, v in R.CHEATS.items()}}


def install(a):
    app, get_db = a.app, a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("tavern_games",)

    # ------------------------------------------------------------------ стол в базе
    def load(cid):
        """(строка, стол) или (строка, None), если стол закрыт."""
        row = get_db().execute("SELECT * FROM tavern_games WHERE campaign_id = ?", (cid,)).fetchone()
        if row is None or row["status"] != "open":
            return row, None
        t = json.loads(row["data"])
        t["opts"] = {**R.OPTS, **t["opts"]}
        return row, t

    def save(cid, t, status="open"):
        get_db().execute("UPDATE tavern_games SET data = ?, status = ? WHERE campaign_id = ?", (json.dumps(t, ensure_ascii=False), status, cid))

    def heroes(cid):
        """Герои кампании, кто может играть: {номер: герой}; тайные помечены veiled."""
        return {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True)}

    def own(ch):
        """Герой, за которого этот человек может сесть."""
        return not ch.get("unknown") and ch["status"] == "alive" and ch["approval"] == "approved" and (a.is_admin() or ch["owner_id"] == a.current_user()["id"])

    def bonus(ch):
        """Числа героя для игр — из листа."""
        calc = ch["calc"]
        sk = {s["id"]: s["bonus_n"] for s in calc["skills"]}
        mod = {x["id"]: int(str(x["mod"]).replace("−", "-")) for x in calc["abilities"]}
        dex = mod.get("dex", 0)
        return {"str": mod.get("str", 0), "acr": sk.get("acrobatics", 0), "han": sk.get("animal", 0), "perc": sk.get("perception", 0), "dexs": next((int(str(x["bonus"]).replace("−", "-")) for x in calc["saves"] if x["id"] == "dex"), dex), "ath": sk.get("athletics", 0), "con": calc.get("con_save_n") or 0, "thr": dex + calc["prof_n"], "sleight": sk.get("sleight", 0), "deception": sk.get("deception", 0),
                "stealth": sk.get("stealth", 0), "insight": sk.get("insight", 0), "pas": calc["passive"]}

    def npc_mods(s):
        """Числа соперника: свои плюс те, что из них следуют."""
        m = {**dict.fromkeys((key for key, _ in R.MODS), 0), **s["mods"]}
        return {**m, "perc": m["pas"] - 10, "dexs": m["acr"], "sleight": m["slt"], "stealth": m["slt"], "deception": m["dec"], "insight": 0}

    class Purse:
        """Деньги и числа мест для правил. Запоминает прежние кошельки: из них собирается «Отменить»."""
        def __init__(self, cid, t):
            self.cid, self.t, self.snap, self.moved, self.people = cid, t, a.Snapshot(), {}, heroes(cid)
            row = get_db().execute("SELECT id FROM tavern_games WHERE campaign_id = ?", (cid,)).fetchone()
            self.snap.row("tavern_games", row["id"])

        def purse(self, k):
            return cash_of(R.seat(self.t, k), self.people)

        def shift(self, k, cp):
            s = R.seat(self.t, k)
            self.moved[k] = self.moved.get(k, 0) + cp
            if s["t"] == "npc":
                s["cash"] += cp
                return
            if s["ref"] not in self.people:         # героя удалили: кошелька больше нет
                return
            self.snap.char(s["ref"])
            st = a.load_char_state(s["ref"])
            coins = dict(st["coins"])
            if cp < 0:
                left = money.pay(coins, -cp)
                if left is None:
                    raise R.Stop(f"{self.name(k)}: не хватает монет.")
                coins.update(left)
            else:
                for m in money.CHANGE:
                    n, cp = divmod(cp, money.VALUE[m])
                    coins[m] = int(coins.get(m, 0) or 0) + n
            st["coins"] = coins
            a.save_char_state(s["ref"], st)
            g.setdefault("owner_toasts", {})[(self.people[s["ref"]]["owner_id"], s["ref"])] = ("own", 0)      # своё окно и так всё показывает

        def take(self, k, cp):
            self.shift(k, -cp)

        def give(self, k, cp):
            self.shift(k, cp)

        def name(self, k):
            return label(R.seat(self.t, k), self.people, True)

        def public(self, k):
            return label(R.seat(self.t, k), self.people, False)

        def mods(self, k):
            s = R.seat(self.t, k)
            if s["t"] == "npc":
                return npc_mods(s)
            if s["ref"] not in self.people:
                raise R.Stop("Этого героя больше нет в отряде.")
            return bonus(self.people[s["ref"]])

    def cash_of(s, people):
        return s["cash"] if s["t"] == "npc" else money.total(a.load_char_state(s["ref"])["coins"]) if s["ref"] in people else 0

    def npc_row(s):
        return get_db().execute("SELECT * FROM npcs WHERE id = ?", (s["ref"],)).fetchone() if s["t"] == "npc" and s.get("ref") else None

    def label(s, people, real):
        """Имя места: real — как знает Мастер, иначе — как видят все (тайный герой и НПС с закрытым именем — «Незнакомец»)."""
        if s is None:
            return NOBODY
        if s["t"] == "pc":
            ch = people.get(s["ref"])
            if ch is None:
                return s.get("shown") or NOBODY          # героя удалили посреди вечера
            return ch["name"] if real and not ch.get("unknown") or not ch["veiled"] else NOBODY
        row = npc_row(s)
        if row is None:
            return s["name"]
        return row["name"] if real or "name" in json.loads(row["revealed"] or "[]") else NOBODY

    def face(s, people, real):
        src, mask = "", 0
        if s["t"] == "pc":
            ch = people.get(s["ref"])
            if ch and (real and not ch.get("unknown") or not ch["veiled"]):
                src = ch["portrait"]
                mask = ch["portrait_mask"] if (ch["portrait_mask"] if ch["portrait_mask"] is not None else -1) >= 0 else ch["id"] % 40
        else:
            row = npc_row(s)
            if row is not None and (real or "portrait" in json.loads(row["revealed"] or "[]")):
                src, mask = row["portrait"], max(row["portrait_mask"], 0)
        return {"src": url_for("portrait_file", name=src) if src else "", "mask": mask}

    # ------------------------------------------------------------------ что видит смотрящий
    def state(cid, row, t, tv=False):
        """Всё для страницы одним словарём. tv=True — телевизор: только общее."""
        gm = a.is_admin() and not tv
        if t is None:
            return {"open": False, "gm": gm, "ready": menu(cid, None) if gm else None}
        people, me = heroes(cid), None if tv else a.current_user()["id"]
        mine = [s["k"] for s in t["seats"] if s["t"] == "pc" and s["ref"] in people and me is not None and people[s["ref"]]["owner_id"] == me and not s.get("gone")]
        out = dict(R.view(t, mine, gm), open=True, gm=gm, tv=t["tv"], seats=[])
        for s in t["seats"]:
            hero = people.get(s["ref"]) if s["t"] == "pc" else None
            real = gm or s["k"] in mine
            x = dict(face(s, people, real), k=s["k"], t=s["t"], name=label(s, people, real), on=s.get("on", ""), gone=bool(s.get("gone")), who=s.get("who", ""))
            if real:
                cash = cash_of(s, people)
                x.update(cash=cash, net=s.get("net", 0), short=t["phase"] == "lobby" and cash < t["stake"])
                x["mods"] = npc_mods(s) if s["t"] == "npc" else bonus(hero) if hero else None
            if gm:
                x["masked"] = label(s, people, False) == NOBODY
                x["pas"] = x["mods"]["pas"] if x["mods"] else 0
                if s["t"] == "npc":
                    x.update(temper=s["temper"], tell=s["tell"])
                    tip = R.advise(t, s["k"], cash)
                    x["tip"] = {"t": tip[0], "do": tip[1]} if tip else None
                    if s.get("slyparty") == t["party"] and t["phase"] != "lobby":
                        x["slysum"] = s["slysum"]
            out["seats"].append(x)
        if tv:
            show = getattr(R.PLAY[t["game"]], "tv", None)
            out["spin"] = show(t) if show and t["phase"] != "lobby" else {}
            return out
        taken = {s["ref"] for s in t["seats"] if s["t"] == "pc" and not s.get("gone")}
        out["mine"] = [{"id": ch["id"], "name": ch["name"], "cash": money.total(a.load_char_state(ch["id"])["coins"])} for ch in people.values() if own(ch) and ch["id"] not in taken] if len(t["seats"]) < MAX_SEATS else []
        if gm:
            out["ready"] = menu(cid, t)
        return out

    def menu(cid, t):
        """Кого Мастер может посадить: готовые соперники и НПС кампании."""
        here = {(s.get("ref"), s.get("id")) for s in t["seats"] if s["t"] == "npc"} if t else set()
        return {"folk": [{"id": x["id"], "n": x["n"], "who": x["who"], "temper": x["temper"], "cash": x["cash"]} for x in R.FOLK if (None, x["id"]) not in here],
                "npcs": [{"id": r["id"], "n": r["name"]} for r in get_db().execute("SELECT id, name FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,)) if (r["id"], None) not in here]}

    # ------------------------------------------------------------------ места
    def add_seat(table, **kw):
        if len(table["seats"]) >= MAX_SEATS:
            raise R.Stop(f"За столом помещается {MAX_SEATS}.")
        table["seq"] += 1
        spec = R.GAMES[table["game"]]
        full = spec.get("back") and sum(not x["on"] for x in table["seats"]) >= spec["seats"][1]
        table["seats"].append({"k": f"s{table['seq']}", "ref": None, "on": "-" if full else "", "net": 0, **kw})      # борцов уже двое: остальные смотрят

    def sit(cid, t, f):
        ch = heroes(cid).get(f.get("hero", type=int))
        if ch is None or not own(ch):
            abort(403)
        old = next((s for s in t["seats"] if s["t"] == "pc" and s["ref"] == ch["id"]), None)
        if old:
            if old.get("gone"):
                raise R.Stop("Вы встали из-за стола. Сесть снова можно, когда партия кончится.")
            return                              # второе нажатие
        add_seat(t, t="pc", ref=ch["id"], shown=NOBODY if ch["veiled"] else ch["name"])

    def whole(v, lo, hi, what):
        try:
            n = int(str(v if v not in (None, "") else 0).replace("−", "-").replace("+", ""))
        except ValueError:
            raise R.Stop(f"{what}: впишите число.")
        if not lo <= n <= hi:
            raise R.Stop(f"{what}: от {lo} до {hi}.")
        return n

    def cp_in(text, what):
        try:
            v = shop.read_price(text) or 0
        except shop.Stop:
            raise R.Stop(f"{what}: напишите, например, 5 зм или 2 см.")
        if v > R.MAX_STAKE:
            raise R.Stop(f"{what}: не больше {R.cash(R.MAX_STAKE)}.")
        return v

    def seat_npc(cid, t, f):
        """Готовый соперник (folk), НПС кампании (npc) или свой (name)."""
        if f.get("folk"):
            x = R.FOLK_BY.get(f["folk"]) or abort(400)
            if any(s.get("id") == x["id"] for s in t["seats"]):
                raise R.Stop(f"{x['n']}: уже за столом.")
            add_seat(t, t="npc", id=x["id"], name=x["n"], who=x["who"], temper=x["temper"], tell=x["tell"], cash=x["cash"], mods=dict(x["m"]))
            return
        base = {"temper": "simple", "tell": "", "cash": 2000, "who": "", "mods": {**dict.fromkeys((key for key, _ in R.MODS), 0), "thr": 2, "pas": 10}}
        nid = f.get("npc", type=int)
        if nid:
            row = get_db().execute("SELECT id, name FROM npcs WHERE id = ? AND campaign_id = ?", (nid, cid)).fetchone() or abort(404)
            if any(s["t"] == "npc" and s["ref"] == nid for s in t["seats"]):
                raise R.Stop(f"{row['name']}: уже за столом.")
            add_seat(t, t="npc", name=row["name"], **{**base, "ref": nid})
            return
        name = shop.words(f.get("name"), 50)
        if not name:
            raise R.Stop("Выберите соперника или впишите имя.")
        add_seat(t, t="npc", name=name, **base)

    def tune_npc(t, s, f):
        if s is None or s["t"] != "npc":
            abort(400)
        if t["phase"] != "lobby":
            raise R.Stop("Числа меняют между партиями.")
        if f.get("temper") not in R.TEMPERS:
            abort(400)
        s.update(temper=f["temper"], tell=shop.words(f.get("tell"), 100), cash=cp_in(f.get("cash"), "В кармане"),
                 mods={key: whole(f.get(key), *((1, 40) if key == "pas" else (-10, 30)), n) for key, n in R.MODS})

    def unseat(t, s):
        """Встать: между партиями место пустеет, посреди партии ставка остаётся в банке до расчёта."""
        if t["phase"] != "lobby" and s["k"] in t["put"]:
            s["gone"] = 1
            R.say(t, s["k"], "встаёт из-за стола", "left")
            R.leave(t, s["k"])
            return
        t["seats"].remove(s)
        for x in t["seats"]:
            if x.get("on") == s["k"]:
                x["on"] = "-"

    def sweep(t):
        """Партия кончилась: места вставших свободны."""
        if t["phase"] == "lobby":
            for s in [s for s in t["seats"] if s.get("gone")]:
                unseat(t, s)

    def tune(t, f):
        if t["phase"] != "lobby":
            raise R.Stop("Правила меняют между партиями.")
        if f.get("game") in R.GAMES and f["game"] != t["game"]:
            t["game"] = f["game"]
            spec = R.GAMES[t["game"]]
            for i, s in enumerate(t["seats"]):
                s["on"] = "-" if spec.get("back") and i >= spec["seats"][1] else ""
        if "stake" in f:
            t["stake"] = cp_in(f.get("stake"), "Ставка")
        if "dice" in f:
            t["opts"]["dice"] = whole(f["dice"], 1, 5, "Костей у каждого")
        if "wild" in f:
            t["opts"]["wild"] = int(f["wild"] == "1")
        if "rolls" in f:
            t["opts"]["rolls"] = whole(f["rolls"], 1, 3, "Бросков")
        if "gambits" in f:
            t["opts"]["gambits"] = whole(f["gambits"], 0, 9, "Гамбитов")
        if "host" in f:
            t["opts"]["host"] = f["host"] if R.seat(t, f["host"]) else ""

    # ------------------------------------------------------------------ действия
    def on_tv(cid):
        scr = a.tv_screen()
        if scr["campaign_id"] == cid and scr["page"] != "party":
            a.tv_screen_set(page="party", arg="", scroll=0)

    def book(cid, purse, text):
        """Движение денег — одной записью лога; отменяет её только Мастер, иначе проигравший вернул бы себе ставку."""
        lid = a.log_event(cid, "Игры в таверне. " + text, kind="item", undo=purse.snap.dump() if purse.moved else None)
        if lid and not a.is_admin():
            get_db().execute("UPDATE log_entries SET user_id = NULL WHERE id = ?", (lid,))

    def sums(pay, purse, sign=""):
        return ", ".join(f"{purse.public(k)}: {sign}{R.cash(v)}" for k, v in pay.items() if v)

    def fresh(t, f, a_):
        """Ход принимается только с того экрана, где он ещё возможен: второе нажатие и опоздавший планшет отсекаются."""
        if a_ in TURNS and f.get("n", type=int) != t["n"]:
            raise R.Stop("Ход уже сменился.")
        if a_ in TOGETHER and (f.get("party", type=int), f.get("round", type=int)) != (t["party"], t["round"]):
            raise R.Stop("Круг уже сменился.")

    def play(cid, t, f):
        """Действие за столом. Возвращает статус стола."""
        do, gm = f.get("do", ""), a.is_admin()
        people = heroes(cid)
        s = R.seat(t, f.get("k"))
        mine = s is not None and s["t"] == "pc" and s["ref"] in people and people[s["ref"]]["owner_id"] == a.current_user()["id"]
        # ---- любой игрок
        if do == "sit":
            sit(cid, t, f)
            return "open"
        if do in ("rise", "back", "act", "cheat", "read", "accuse"):
            if s is None:
                raise R.Stop("Этого места за столом уже нет.")
            if not (gm or mine):
                abort(403)
            if s.get("gone"):
                raise R.Stop("Вы уже встали из-за стола.")
            if do == "back":
                if t["phase"] != "lobby" or not R.GAMES[t["game"]].get("back"):
                    raise R.Stop("Место меняют между партиями.")
                on = f.get("on") or ""
                if on not in ("", "-") and (on == s["k"] or (R.seat(t, on) or {"on": "x"}).get("on")):
                    raise R.Stop("Поставить можно на того, кто играет.")
                s["on"] = on
                for x in t["seats"]:
                    if on and x.get("on") == s["k"]:
                        x["on"] = "-"
            else:
                purse = Purse(cid, t)
                with R.use(purse):
                    if do == "rise":                     # ждали именно его — партия идёт дальше: покеру на костях для этого нужны кошельки
                        unseat(t, s)
                    elif do == "act":
                        fresh(t, f, f.get("a"))
                        R.act(t, s["k"], f.get("a"), f, purse, gm)
                    elif do == "accuse":
                        R.accuse(t, s["k"], f.get("to"))
                    elif not mine and s["t"] == "pc" and not gm:
                        abort(403)
                    else:
                        (R.cheat_ask if do == "cheat" else R.read_ask)(t, s["k"], f, purse)
                if purse.moved:
                    book(cid, purse, f"{R.GAMES[t['game']]['n']}: " + sums({k: -v for k, v in purse.moved.items()}, purse, "в банк "))
            return "open"
        # ---- только Мастер
        if not gm:
            abort(403)
        purse = Purse(cid, t)
        with R.use(purse):
            if do == "tune":
                tune(t, f)
            elif do == "tv":
                t["tv"] = int(f.get("v") == "1")
                if t["tv"]:
                    on_tv(cid)
            elif do == "npc":
                seat_npc(cid, t, f)
            elif do == "npcset":
                tune_npc(t, s, f)
            elif do == "start":
                if f.get("n", type=int) != t["n"]:
                    raise R.Stop("Партия уже началась.")
                R.start(t, purse)
                if t["tv"]:
                    on_tv(cid)
                book(cid, purse, f"{R.GAMES[t['game']]['n']}, " + (f"ставка {R.cash(t['stake'])}, в банке {R.cash(R.bank(t))}" if t["stake"] else "на интерес") + ". " + ", ".join(purse.public(k) for k in t["put"]))
            elif do == "pay":
                if f.get("n", type=int) != t["n"]:
                    raise R.Stop("Банк уже отдан.")
                game, win = R.GAMES[t["game"]]["n"], [purse.public(k) for k in (t["res"] or {"win": []})["win"]]
                pay = R.settle(t, purse)
                for k, cp in pay.items():
                    x = R.seat(t, k)
                    ch = people.get(x["ref"]) if x["t"] == "pc" else None
                    if ch and ch["owner_id"] and ch["owner_id"] != a.current_user()["id"]:
                        tid = get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (ch["owner_id"], f"{ch['name']}: выигрыш {R.cash(cp)}", url_for("tavern_table", cid=cid), a.now())).lastrowid
                        g.setdefault("owner_toasts", {})[(ch["owner_id"], ch["id"])] = ("own", tid)
                book(cid, purse, f"{game}: " + (sums(pay, purse) or ("победа: " + ", ".join(win) if win else "без победителя")))
                sweep(t)
            elif do in ("refund", "close"):
                if t["phase"] != "lobby":
                    back = R.refund(t, purse)
                    if back:
                        book(cid, purse, f"{R.GAMES[t['game']]['n']}: ставки возвращены. " + sums(back, purse))
                    sweep(t)
                elif do == "refund":
                    raise R.Stop("Партия не идёт.")
                if do == "close":
                    return "closed"
            elif do == "final":
                if t["game"] != "ante" or t["phase"] != "play":
                    raise R.Stop("Гамбиты сейчас не играют.")
                tavern_ante.Ante.curtain(t, f.get("v") == "1")
            elif do == "answer":
                if f.get("v") not in ("ok", "no", "caught"):
                    abort(400)
                R.answer(t, f.get("i", type=int), f["v"])
            elif do == "verdict":
                R.verdict(t, f.get("v") == "1")
            elif do == "sly":
                R.npc_cheat(t, f.get("k"), f, purse)
            elif do == "whisper":
                who, to = s, R.seat(t, f.get("to"))
                if who is None or to is None or to["t"] != "pc":
                    abort(400)
                R.whisper(t, to["k"], f"{purse.public(who['k'])}: {R.WHISPERS[t['game']]}", "watch")
            else:
                abort(400)
        return "open"

    # ------------------------------------------------------------------ адреса
    def door(cid):
        c = a.get_campaign(cid)
        if not a.can_see_campaign(cid) or a.is_spectator():
            abort(403)
        return c

    @app.route("/campaign/<int:cid>/table")
    @a.login_required
    def tavern_table(cid):
        c = door(cid)
        row, t = load(cid)
        now = state(cid, row, t)
        if request.args.get("json"):
            return now
        return render_template("tavern_games.html", c=c, state=now, stat=dict(STATIC, tempers=R.TEMPERS, mods=R.MODS) if a.is_admin() else STATIC, place=a.app.jinja_env.globals["tavern_chip"](cid))

    @app.route("/campaign/<int:cid>/table", methods=["POST"])
    @a.login_required
    def tavern_do(cid):
        door(cid)
        db, f = get_db(), request.form
        db.execute("BEGIN IMMEDIATE")            # деньги и ход читаются и пишутся одним куском: двое разом не разойдутся
        try:
            row, t = load(cid)
            if f.get("do") == "open":
                if not a.is_admin():
                    abort(403)
                if t is None:
                    t = R.new_table()
                    tune(t, f)
                    t["n"] = (json.loads(row["data"]).get("n", 0) if row else 0) + 1
                    if row is None:
                        db.execute("INSERT INTO tavern_games (campaign_id, data, created_at) VALUES (?, '{}', ?)", (cid, a.now()))
                    on_tv(cid)
                    name = R.GAMES[t["game"]]["n"]
                    a.notify_campaign(cid, f"Садитесь играть: {name}, " + (f"ставка {R.cash(t['stake'])}" if t["stake"] else "на интерес"), url_for("tavern_table", cid=cid))
                status = "open"
            else:
                if t is None:
                    raise R.Stop("Стол уже убрали.")
                op = str(f.get("op") or "")[:40]
                if op and op in t["ops"]:            # то же нажатие пришло второй раз
                    db.rollback()
                    return {"ok": True, "state": state(cid, *load(cid))}
                status = play(cid, t, f)
                if op:
                    t["ops"] = (t["ops"] + [op])[-60:]
            save(cid, t, status)
        except R.Stop as e:
            db.rollback()
            return {"ok": False, "error": str(e), "state": state(cid, *load(cid))}, 409
        a.bump(cid)
        db.commit()
        return {"ok": True, "state": state(cid, *load(cid))}

    # ------------------------------------------------------------------ «Отряд» и телевизор
    def party_view(cid):
        """Кнопка и плашка на «Отряде»: идёт ли игра, кто из героев уже сидит, чей ход."""
        _, t = load(cid)
        if t is None:
            return None
        waits = R.PLAY[t["game"]].waits(t) if t["phase"] == "play" else []
        seats = {s["ref"]: s["k"] for s in t["seats"] if s["t"] == "pc" and not s.get("gone")}
        return {"game": R.GAMES[t["game"]]["n"], "stake": R.cash(t["stake"]) if t["stake"] else "на интерес", "phase": t["phase"], "seated": set(seats), "turn": {ref for ref, k in seats.items() if k in waits},
                "wait": len(t["asks"]) + bool(t["acc"])}

    def tv(cid):
        row, t = load(cid)
        return state(cid, row, t, tv=True) if t is not None and t["tv"] else None

    a.tavern_tv = tv
    app.jinja_env.globals.update(tavern_party=party_view)
    a.HELP["tavern_games"] = {
        "gm": "Откройте стол и посадите соперников. Игроки садятся сами со своих планшетов.\n"
              "«Начать партию» снимает ставку у всех. Когда партия сыграна, банк ждёт вас: это время для обвинений. «Отдать банк» раздаёт выигрыш.\n"
              "За НПС бросаете и вписываете вы. Под именем НПС сайт пишет, как поступил бы этот характер.\n"
              "Карты в «Ставке трёх драконов» раздаёт сайт. «Последний гамбит» закончит игру после текущего.\n"
              "В шахматах ход можно вернуть. Партию можно оставить и доиграть в другой вечер.\n"
              "Планшет отключился — сходите за игрока сами: нажмите на его место.\n"
              "Бой, перерыв или карта убирают стол с телевизора, но партия не теряется.\n"
              "Каждое движение денег есть в логе, «Отменить» возвращает и монеты, и ход партии.",
        "pl": "Садитесь за стол и ждите начала партии: ставка снимется сама. Кости бросаете настоящие, сюда вписываете, что выпало.\n"
              "Тайные кости и карты не видит никто, кроме вас и Мастера.\n"
              "Правила игры и откуда они взяты — внизу экрана.\n"
              "Встали посреди партии — ставка остаётся в банке."}
    a.HELP["tavern_sly"] = {
        "gm": "Попытку видите только вы. «Сошло с рук» даёт игроку его преимущество. «Не вышло» — просто нельзя. «Поймать» — все видят, ставка сгорает.\n"
              "Рядом стоит пассивная Внимательность сидящих: кто выше итога, тот мог заметить.",
        "pl": "Раз за партию. Впишите бросок: его увидит только Мастер и ответит, сошло ли с рук. Пойманный теряет ставку и место в партии."}
