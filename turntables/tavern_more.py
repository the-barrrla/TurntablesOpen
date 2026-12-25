"""Ещё игры в таверне: драконьи шахматы, крысиные бега, напёрстки, кулачный круг. Стол, деньги и общие ходы — turntables/tavern_rules.py.

Откуда правила, написано у каждой игры в GAMES (src) и в docs/proposals/tavern-games/README.md: что по источнику, а что решено здесь.
"""
import random

from turntables import tavern_chess as C
from turntables import tavern_rules as R

RNG = random.SystemRandom()
TRACK, PACE, HOLD_DC, SAVE_DC = 48, 8, 12, 15          # бега: дорожка и шаг десятками футов (480 и 80 футов), Сл удержать и Сл не выпустить
LUCK = {4: ("stitch", "закололо в боку", -4), 5: ("cheese", "сырная корка: стоит и грызёт", None), 6: ("crowd", "толпа ревёт, крыса припустила", 2), 7: ("crowd", "толпа ревёт, крыса припустила", 2), 8: ("loose", "рвётся из рук", 0)}
STYLES = {"ath": "Силой", "acr": "Ловкостью"}
KO_DC, BOUTS, TO_WIN = 15, 5, 3
CUPS = ("левый", "средний", "правый")


class Chess:
    """Драконьи шахматы: ходы и мат — tavern_chess. Золотые ходят первыми, цвета меняются каждую партию."""
    @staticmethod
    def begin(t, first):
        b = C.setup()
        t["turn"] = first
        return {"b": b, "gold": first, "red": R.after(t, first, t["play"]), "check": False, "last": None, "log": [], "taken": {k: "" for k in t["play"]}, "seen": {b + "g": 1}, "quiet": 0, "offer": None, "prev": [], "why": ""}

    @staticmethod
    def side(t, k):
        return t["g"]["gold"] == k

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        foe = g["red"] if cls.side(t, k) else g["gold"]
        if a == "move":
            R.my_turn(t, k)
            i, j = C.parse(f.get("from")), C.parse(f.get("to"))
            if (i, j) not in C.legal(g["b"], cls.side(t, k)):
                raise R.Stop("Король под ударом: этот ход его не спасает." if g["check"] and i is not None and j is not None and j in C.moves(g["b"], i) else "Эта фигура так не ходит.")
            was, took = g["b"], g["b"][j]
            g["prev"] = (g["prev"] + [{x: g[x] for x in ("b", "check", "last", "log", "quiet")} | {"taken": dict(g["taken"]), "k": k}])[-8:]
            g["b"] = C.play(was, i, j)
            far = was[i] in "Rr" and j < 192
            if took != ".":
                g["taken"][k] += took
            g["quiet"] = 0 if took != "." or was[i] in "SsWwDd" else g["quiet"] + 1
            side = not cls.side(t, k)
            g["check"], can = C.check(g["b"], side), C.legal(g["b"], side)
            g["last"], g["offer"] = [C.name(i), C.name(j)], None
            text = f"{C.PIECES[was[i].upper()][0]} {C.name(i)}" + (" дышит на " if far else " бьёт " if took != "." else " → ") + C.name(j) + (f", {C.PIECES[took.upper()][0].lower()}" if took != "." else "") + (". Мат" if g["check"] and not can else ". Шах" if g["check"] else "")
            g["log"] = (g["log"] + [text])[-8:]
            R.say(t, k, text, "take" if took != "." else "step")
            t["round"] += k != g["gold"]
            if not can and g["check"]:
                g["why"] = "мат"
                t["out"][foe] = "mate"
                R.last_standing(t)
                return
            pos = g["b"] + "gr"[side is False]
            g["seen"] = {pos: 1} if not g["quiet"] else {**g["seen"], pos: g["seen"].get(pos, 0) + 1}
            why = "пат" if not can else "позиция повторилась трижды" if g["seen"][pos] >= 3 else "пятьдесят ходов без взятий" if g["quiet"] >= 100 else ""
            if why:
                return cls.draw(t, why)
            t["turn"] = foe
        elif a == "offer":
            if g["offer"] == foe:
                return cls.draw(t, "по согласию")
            g["offer"] = k
            R.say(t, k, "предлагает ничью", "bid")
        elif a == "refuse":
            if g["offer"] != foe:
                raise R.Stop("Ничью никто не предлагает.")
            g["offer"] = None
            R.say(t, k, "играет дальше", "stop")
        elif a == "yield":
            g["why"] = "соперник сдался"
            t["out"][k] = "yield"
            R.say(t, k, "сдаётся", "fold")
            R.last_standing(t)
        elif a == "back":
            if not gm:
                raise R.Stop("Вернуть ход может Мастер.")
            if not g["prev"]:
                raise R.Stop("Возвращать нечего.")
            was, pos = g["prev"].pop(), g["b"] + "gr"[not cls.side(t, t["turn"])]
            t["turn"] = was.pop("k")
            t["round"] = max(1, t["round"] - (t["turn"] != g["gold"]))
            # тихий ход вычёркиваем из счёта повторений; после взятия или хода пешки счёт начинался заново
            seen = {**g["seen"], pos: g["seen"].get(pos, 1) - 1} if g["quiet"] else {was["b"] + "gr"[not cls.side(t, t["turn"])]: 1}
            g.update(was, offer=None, seen=seen)
            R.say(t, t["turn"], "ход возвращён", "stop")
        else:
            raise R.Stop("Такого хода в этой игре нет.")

    @staticmethod
    def draw(t, why):
        t["g"]["why"] = "ничья: " + why
        R.finish(t, [list(R.alive(t))])

    @staticmethod
    def left(t, k, was):
        R.last_standing(t)

    @staticmethod
    def waits(t):
        return [t["turn"]] if t["turn"] else []

    @staticmethod
    def pub(t):
        return {x: t["g"][x] for x in ("b", "gold", "red", "check", "last", "log", "taken", "offer", "why")}

    @classmethod
    def own(cls, t, k):
        """Ходы того, чья очередь: {откуда: [куда]}."""
        out = {}
        if t["phase"] == "play" and t["turn"] == k:
            for i, j in C.legal(t["g"]["b"], cls.side(t, k)):
                out.setdefault(C.name(i), []).append(C.name(j))
        return {"moves": out}

    @classmethod
    def advise(cls, t, k, bold):
        b = t["g"]["b"]
        m = C.advise(b, cls.side(t, k), bold)
        return m and (f"{C.PIECES[b[m[0]].upper()][0]} {C.name(m[0])} → {C.name(m[1])}", {"a": "move", "from": C.name(m[0]), "to": C.name(m[1])})


class Rats:
    """Крысиные бега. stage: luck — к8, что случилось на дорожке, hold — крыса рвётся из рук, run — погоняют, photo — нос к носу."""
    @staticmethod
    def begin(t, first):
        ks = t["play"]
        return {"stage": "run", "pos": dict.fromkeys(ks, 0), "in": {}, "loose": [], "luck": None, "last": None, "pool": [], "caller": first}

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        if a == "luck":
            if g["stage"] != "luck":
                raise R.Stop("Сейчас бросают не это.")
            R.my_turn(t, k)
            v = R.number(f, "val", 1, 8, "На к8")
            t["turn"], g["stage"] = None, "run"
            if v in LUCK:
                what, text, d = LUCK[v]
                who = RNG.choice(R.alive(t))
                g["luck"] = {"k": who, "what": what, "d": d, "v": v}
                R.say(t, who, text, "luck")
                if what == "loose" and who not in g["loose"]:
                    g["stage"] = "hold"
            else:
                g["luck"] = {"k": None, "what": "", "d": 0, "v": v}
                R.say(t, None, f"На к8 {v}: дорожка чиста", "stop")
            cls.check(t)
        elif a == "hold":
            if g["stage"] != "hold" or g["luck"]["k"] != k:
                raise R.Stop("Удерживать некого.")
            total = R.number(f, "raw", 1, 20, "На к20") + ctx.mods(k)["dexs"]
            if total < SAVE_DC:
                g["loose"].append(k)
            R.say(t, k, f"{total} против {SAVE_DC}: " + ("крыса вырвалась и бежит сама" if total < SAVE_DC else "удержать удалось"), "bust" if total < SAVE_DC else "stop")
            g["stage"] = "run"
            cls.check(t)
        elif a == "run":
            if g["stage"] not in ("run", "photo") or k not in cls.waits(t):
                raise R.Stop("Ждём остальных." if k in g["in"] else "Сейчас бросать не нужно.")
            raw = R.number(f, "raw", 1, 20, "На к20")
            g["in"][k] = {"raw": raw, "sum": raw + (ctx.mods(k)["han"] if g["stage"] == "run" else 0)}
            if g["stage"] == "run":
                t["perk"].pop(k, None)
            cls.check(t)
        else:
            raise R.Stop("Такого хода в этой игре нет.")

    @classmethod
    def check(cls, t):
        """Все погнали — крысы бегут; все бросили на фотофинише — победитель."""
        g, live = t["g"], R.alive(t)
        if g["stage"] == "photo":
            g["pool"] = [k for k in g["pool"] if k in live]
            if all(k in g["in"] for k in g["pool"]):
                best = max([g["in"][k]["sum"] for k in g["pool"]] or [0])
                top = [k for k in g["pool"] if g["in"][k]["sum"] == best]
                R.say(t, top[0] if len(top) == 1 else None, f"нос впереди, {best}" if len(top) == 1 else "Нос к носу: ничья", "best")
                cls.over(t, top)
            return
        if g["stage"] != "run" or cls.waits(t):
            return
        by = {}
        for k in live:
            x, luck = g["in"].get(k), g["luck"] if g["luck"] and g["luck"]["k"] == k else None
            d = 0 if not x else (2 if x["sum"] >= HOLD_DC + 5 else 1) if x["sum"] >= HOLD_DC else -2 if x["sum"] <= HOLD_DC - 5 else -1
            go = 0 if luck and luck["what"] == "cheese" else PACE + d + (luck["d"] if luck else 0)
            g["pos"][k] += go
            by[k] = {"sum": x and x["sum"], "go": go}
        g["last"], g["in"] = {"by": by, "round": t["round"]}, {}
        top = max(live, key=lambda k: g["pos"][k])
        R.say(t, top, f"впереди, {min(TRACK, g['pos'][top]) * 10} футов", "run")
        home = [k for k in live if g["pos"][k] >= TRACK]
        if len(home) == 1:
            return cls.over(t, home)
        if home:
            g.update(stage="photo", pool=home)
            R.say(t, None, "Финиш разом: чей нос впереди", "extra")
        else:
            g["stage"], g["luck"] = "luck", None
            g["caller"] = t["turn"] = R.after(t, g["caller"], live)
        t["round"] += 1

    @staticmethod
    def over(t, top):
        g = t["g"]
        rest = [k for k in R.alive(t) if k not in top]
        R.finish(t, [top] + [[k for k in rest if g["pos"][k] == p] for p in sorted({g["pos"][k] for k in rest}, reverse=True)])

    @classmethod
    def left(cls, t, k, was):
        g = t["g"]
        g["in"].pop(k, None)
        if was:
            t["turn"] = g["caller"] = R.after(t, k, R.alive(t))
        if g["stage"] == "hold" and g["luck"]["k"] == k:
            g["stage"] = "run"
        cls.check(t)

    @staticmethod
    def waits(t):
        g = t["g"]
        if g["stage"] == "luck":
            return [t["turn"]]
        if g["stage"] == "hold":
            return [g["luck"]["k"]]
        return [k for k in (g["pool"] if g["stage"] == "photo" else R.alive(t)) if k not in g["in"] and (g["stage"] == "photo" or k not in g["loose"])]

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"stage": g["stage"], "pos": g["pos"], "in": list(g["in"]), "loose": g["loose"], "luck": g["luck"], "last": g["last"], "pool": g["pool"], "track": TRACK, "dc": HOLD_DC, "save": SAVE_DC}

    @staticmethod
    def advise(t, k, bold):
        return None


class Shell:
    """Напёрстки. stage: hide — ведущий кладёт горошину, look — следят, pick — выбирают, show — подняли. Горошина (cup) — тайна до конца."""
    solo = "Напёрстки крутит ведущий. Нужен хотя бы один, кто ставит."

    @staticmethod
    def cost(t, k, play, first):
        """Ведущий отвечает деньгами за каждого, кто ставит."""
        return t["stake"] * (len(play) - 1 if k == R.host_of(t, play, first) else 1)

    @staticmethod
    def begin(t, first):
        host = R.host_of(t, t["play"], first)
        t["turn"] = host
        return {"stage": "hide", "host": host, "cup": None, "start": None, "swaps": [], "sum": 0, "look": {}, "pick": {}, "palm": 0, "show": None}

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        if a == "hide":
            if g["stage"] != "hide" or k != g["host"]:
                raise R.Stop("Горошину кладёт ведущий.")
            cup = R.number(f, "cup", 0, 2, "Напёрсток")
            raw = R.number(f, "raw", 1, 20, "На к20")
            g["sum"], g["start"] = raw + ctx.mods(k)["sleight"], cup
            for _ in range(max(6, min(14, 5 + g["sum"] // 3))):
                x, y = RNG.sample(range(3), 2)
                g["swaps"].append([x, y])
                cup = y if cup == x else x if cup == y else cup
            g["cup"], g["stage"], t["turn"] = cup, "pick", None
            R.say(t, k, "крутит напёрстки", "spin")
        elif a == "look":
            if g["stage"] != "pick" or k == g["host"]:
                raise R.Stop("Сейчас следить не за чем.")
            if k in g["look"]:
                raise R.Stop("Вы уже следили за руками.")
            total = R.number(f, "raw", 1, 20, "На к20") + ctx.mods(k)["perc"]
            g["look"][k] = {"sum": total, "ok": total > g["sum"]}
        elif a == "pick":
            if g["stage"] != "pick" or k == g["host"]:
                raise R.Stop("Выбирать ещё рано.")
            if k in g["pick"]:
                raise R.Stop("Вы уже выбрали.")
            g["pick"][k] = R.number(f, "cup", 0, 2, "Напёрсток")
            R.say(t, k, "выбирает", "cup")
            cls.check(t)
        elif a == "palm":
            if k != g["host"] or not t["perk"].get(k) or g["stage"] != "pick":
                raise R.Stop("Сейчас горошину не спрятать.")
            t["perk"].pop(k)
            g["palm"] = 1
            R.whisper(t, k, "Горошина у вас в ладони: под напёрстками пусто.", "ok")
        else:
            raise R.Stop("Такого хода в этой игре нет.")

    @classmethod
    def check(cls, t):
        g = t["g"]
        them = [k for k in R.alive(t) if k != g["host"]]
        if g["stage"] != "pick" or any(k not in g["pick"] for k in them):
            return
        right = [k for k in them if not g["palm"] and g["pick"][k] == g["cup"]]
        spare = [c for c in range(3) if c not in g["pick"].values()]
        seen = g["cup"] if not g["palm"] else spare[0] if spare else None          # спрятанную горошину ведущий «находит» там, куда никто не указал
        g["stage"], g["show"] = "show", {"cup": seen, "pick": g["pick"], "right": right}
        R.say(t, None, "Под напёрстками пусто" if seen is None else f"Горошина: {CUPS[seen]}", "lift")
        R.finish(t, [right, [g["host"]]] if right else [[g["host"]]])

    @staticmethod
    def pay(t, ranks):
        """Угадавший получает вдвое. Ведущего поймали или он ушёл — вдвое получает каждый, кто остался."""
        g, stake, live = t["g"], t["stake"], [k for grp in ranks for k in grp]
        left, out = R.bank(t), {}
        if g["host"] in live:
            for k in (g["show"] or {"right": []})["right"]:
                if k in live:
                    out[k] = 2 * stake
                    left -= 2 * stake
            out[g["host"]] = left
        elif live:
            for i, k in enumerate(live):
                out[k] = left // len(live) + (i < left % len(live))
        return {k: v for k, v in out.items() if v}

    @classmethod
    def left(cls, t, k, was):
        g = t["g"]
        g["pick"].pop(k, None)
        if k == g["host"]:
            return R.finish(t, [R.alive(t)])
        cls.check(t)

    @staticmethod
    def waits(t):
        g = t["g"]
        return [g["host"]] if g["stage"] == "hide" else [k for k in R.alive(t) if k != g["host"] and k not in g["pick"]] if g["stage"] == "pick" else []

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"stage": g["stage"], "host": g["host"], "in": list(g["pick"]) if g["stage"] != "show" else [], "show": g["show"], "tempo": max(230, 620 - 18 * max(0, g["sum"])) if g["swaps"] else 0}

    @staticmethod
    def tv(t):
        """Телевизору — само кручение: за ним следят глазами. На планшеты оно не уходит."""
        g = t["g"]
        return {"start": g["start"], "swaps": g["swaps"]} if g["stage"] in ("pick", "show") else {}

    @staticmethod
    def own(t, k):
        g = t["g"]
        if k == g["host"]:
            return {"cup": g["cup"], "sum": g["sum"], "palm": g["palm"]}
        look = g["look"].get(k)
        return {"look": look, "saw": g["cup"] if look and look["ok"] else None, "pick": g["pick"].get(k)}

    @staticmethod
    def advise(t, k, bold):
        g = t["g"]
        if g["stage"] == "hide":
            c = (t["party"] * 7 + t["seq"]) % 3
            return f"Положит под {CUPS[c]}", {"a": "hide", "cup": c}
        look = g["look"].get(k)
        if not look:
            return "Присмотрится к рукам", {"a": "look"}
        c = g["cup"] if look["ok"] else (look["sum"] + t["seq"]) % 3
        return f"Выберет {CUPS[c]}" + ("" if look["ok"] else " наугад"), {"a": "pick", "cup": c}


class Fist:
    """Кулачный круг. stage: hit — оба бьют, save — устоит ли пропустивший."""
    @staticmethod
    def begin(t, first):
        return {"stage": "hit", "wins": dict.fromkeys(t["play"], 0), "bout": 1, "in": {}, "last": None, "down": None}

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        x, y = t["play"]
        if a == "hit":
            if g["stage"] != "hit" or k in g["in"]:
                raise R.Stop("Удар уже выбран, ждём соперника." if k in g["in"] else "Сначала пусть устоит на ногах.")
            if f.get("style") not in STYLES:
                raise R.Stop("Выберите, чем берёте: силой или ловкостью.")
            raw = R.number(f, "raw", 1, 20, "На к20")
            g["in"][k] = {"style": f["style"], "raw": raw, "sum": raw + ctx.mods(k)[f["style"]]}
            t["perk"].pop(k, None)
            if len(g["in"]) < 2:
                return
            by, g["in"] = g["in"], {}
            win = None if by[x]["sum"] == by[y]["sum"] else x if by[x]["sum"] > by[y]["sum"] else y
            foe = y if win == x else x
            hard = bool(win) and (by[win]["raw"] == 20 or by[win]["sum"] - by[foe]["sum"] > 5)
            g["last"], g["down"] = {"by": by, "win": win, "hard": hard, "bout": g["bout"]}, None
            t["round"] += 1
            R.say(t, win, f"{by[win]['sum']} против {by[foe]['sum']}: раунд выигран" if win else f"По {by[x]['sum']}: раунд заново", "push")
            if not win:
                return
            g["wins"][win] += 1
            if hard and g["wins"][win] < TO_WIN:
                g["stage"], g["down"] = "save", foe
                R.say(t, foe, f"пропускает тяжёлый удар, Сл {KO_DC}", "sway")
            else:
                cls.onward(t, win, foe)
        elif a == "save":
            if g["stage"] != "save" or k != g["down"]:
                raise R.Stop("Сейчас держаться не нужно.")
            total = R.number(f, "raw", 1, 20, "На к20") + ctx.mods(k)["con"]
            t["round"] += 1
            if total < KO_DC:
                R.say(t, k, f"{total} против {KO_DC}: нокаут", "fell")
                t["out"][k] = "ko"
                R.last_standing(t)
                return
            R.say(t, k, f"{total} против {KO_DC}: стоит на ногах", "stop")
            g["stage"] = "hit"
            cls.onward(t, y if k == x else x, k)
        else:
            raise R.Stop("Такого хода в этой игре нет.")

    @staticmethod
    def onward(t, win, foe):
        g = t["g"]
        if g["wins"][win] >= TO_WIN:
            t["out"][foe] = "lost"
            R.last_standing(t)
        else:
            g["bout"] += 1

    @staticmethod
    def left(t, k, was):
        R.last_standing(t)

    @staticmethod
    def waits(t):
        g = t["g"]
        return [g["down"]] if g["stage"] == "save" else [k for k in R.alive(t) if k not in g["in"]]

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"stage": g["stage"], "wins": g["wins"], "bout": g["bout"], "bouts": BOUTS, "need": TO_WIN, "in": list(g["in"]), "last": g["last"], "down": g["down"], "dc": KO_DC}

    @staticmethod
    def own(t, k):
        return {"in": t["g"]["in"].get(k)}

    @staticmethod
    def advise(t, k, bold):
        if t["g"]["stage"] == "save":
            return None
        m = R.seat(t, k)["mods"]
        s = "ath" if m.get("ath", 0) >= m.get("acr", 0) else "acr"
        return f"Возьмёт {STYLES[s].lower()}", {"a": "hit", "style": s}
