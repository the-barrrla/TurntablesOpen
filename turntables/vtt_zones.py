"""Поле: зоны срабатывают сами. Существо вошло в «Лунный луч», начало или закончило ход в «Облаке кинжалов»,
прошло по «Шипам» — сайт заводит обычную просьбу о спасброске (turntables/group_saves.py): у Мастера строка в списке рядом с картой,
у героя окно спасброска. Урон без спасброска — та же строка, только с полем для выпавших костей. Сам сайт ничего не бросает.

Правила (Книга игрока; Sage Advice):
  • вход считается один раз за ход; зону создали на существе или сдвинули на него — это не вход; вытолкнули в неё — вход;
  • «за каждые 5 футов» — сайт считает футы, пройденные внутри;
  • заклинатель со своей зоной, что ездит с ним, не задет; «Духовные стражи» не трогают его сторону.
Срок в раундах: у заклинаний без концентрации — свой, у нарисованной зоны — какой задал Мастер. Срок не тикает, а считается от раунда,
поэтому отмена хода его возвращает.

  K.zone_enter(m, c, moves) — фишки прошли по клеткам: просьбы заведены → ({ключ истории: шаг}, [что показать игроку]);
  K.zone_rise(m, c, t, to)  — фишка сменила высоту;
  K.zone_hints(...)         — подсказки словами о зонах, которые не спросят сами;
  K.zone_left(m, p)         — сколько раундов осталось; K.zone_info(...) — что делает зона, для плашки области;
  K.zone_edit(m, p, f)      — правка Мастера; K.zone_restore(m, key, way) — отмена и повтор хода фишки.
Подключается из turntables/vtt.py после vtt_aoe: install(a, K).
"""
import json
import re

from . import combat_rules as CR
from . import dnd_data as D
from . import hero_gifts
from . import homebrew as HB
from . import spell_numbers as SN
from . import vtt_geom as G
from .group_saves import AB_NAME, AB_SHORT

WHEN = {"enter": "вход", "start": "начало хода", "end": "конец хода", "step": "за каждые 5 фт."}
MAX_ROUNDS = 100          # дольше десяти минут в бою срок не нужен

IN_START, IN_END = ("enter", "start"), ("enter", "end")
# когда действует зона заклинания; рядом — чем это срабатывание отличается от чисел самого заклинания
RULES = {
    "moonbeam": {"when": IN_START}, "sleet-storm": {"when": IN_START, "ground": 1}, "cloudkill": {"when": IN_START}, "zone-of-truth": {"when": IN_START},
    "cloud-of-daggers": {"when": IN_START}, "dark-star": {"when": IN_START}, "web": {"when": IN_START},
    "black-tentacles": {"when": IN_START, "held": "restrained", "ground": 1},
    "spirit-guardians": {"when": IN_START, "foes": 1}, "sickening-radiance": {"when": IN_START, "exh": 1},
    "ravenous-void": {"when": IN_START, "ab": "", "dice": "5к10", "dt": "force"},
    "insect-plague": {"when": IN_END}, "incendiary-cloud": {"when": IN_END}, "create-bonfire": {"when": IN_END},
    "grease": {"when": IN_END, "ground": 1}, "transmute-rock": {"when": IN_END, "ground": 1},
    "wall-of-fire": {"when": IN_END, "ab": "", "half": False},
    "stinking-cloud": {"when": ("start",)}, "gust-of-wind": {"when": ("start",)}, "maelstrom": {"when": ("start",)}, "maddening-darkness": {"when": ("start",)},
    "storm-sphere": {"when": ("end",)}, "dawn": {"when": ("end",)}, "dust-devil": {"when": ("end",)}, "flaming-sphere": {"when": ("end",)},
    "whirlwind": {"when": ("enter",)}, "spike-growth": {"when": ("step",), "ab": "", "ground": 1},
    "hunger-of-hadar": {"when": ("start", "end"), "ab": "", "dice": "2к6", "dt": "cold", "at": {"end": {"ab": "dex", "dice": "2к6", "dt": "acid"}}},
}
# в тексте есть «начинает ход» или «входит», но зона работает иначе: только часть заклинания, лечение, одна цель, действие заклинателя
QUIET = {"fear", "symbol", "confusion", "slow", "control-water", "control-winds", "healing-spirit", "tashas-caustic-brew", "investiture-of-flame", "aura-of-life",
         "earthquake", "tsunami", "weird", "watery-sphere", "snare", "antipathy-sympathy", "alarm"}


def derive(text):
    """Моменты из описания (заклинания из мастерской и загруженные): «впервые за ход входит», «начинает там ход», «оканчивает», «за каждые 5 футов»."""
    text = text or ""
    got = [("enter", r"первы\w+(?: раз)? за (?:ход|раунд)[^.]{0,60}(?:вход|попада|оказыва|перемеща)|(?:вход\w+|попада\w+)[^.]{0,40}первы\w+(?: раз)? за (?:ход|раунд)"
                     r"|входящ\w+ в (?:эту |эти )?(?:область|неё|него|зону)|(?:начина|оканчива|заканчива)\w+[^.]{0,30}или вход\w+ в "),
           ("start", r"начина\w+[^.]{0,40}\bход\b|наход\w+[^.]{0,60}в начале своего хода"), ("end", r"(?:оканчива|заканчива)\w+[^.]{0,40}\bход\b"), ("step", r"за каждые 5")]
    return tuple(k for k, rx in got if re.search(rx, text))


def install(a, K):
    get_db, jload = a.get_db, K.jload

    def on(c):
        return bool(K.vtt_rules(c).get("zones_auto", True))

    # ---------------- чей ход ----------------
    def where(cid, mid=None):
        """Где бой: {"cb", "rnd", "turn", "idx": {кто: место в очереди}, "who"} или None. mid — только если бой идёт на этом поле."""
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        order = a.combat_order(cb["id"]) if cb is not None and mid in (None, cb["map_id"]) else []
        if not order or order[min(cb["turn"], len(order) - 1)]["initiative"] is None:
            return None
        turn = min(cb["turn"], len(order) - 1)
        return {"cb": cb["id"], "rnd": cb["round"], "turn": turn, "idx": {r["id"]: i for i, r in enumerate(order)}, "who": order[turn]["id"]}

    # ---------------- срок ----------------
    def left(m, p, pos=False):
        """Сколько раундов осталось зоне; None — срока нет. Считается от раунда, на котором она кончится, поэтому отмена хода возвращает и его."""
        z = p.get("zone") or {}
        if not z.get("rounds") or z.get("conc"):
            return None
        pos, till = where(m["campaign_id"], m["id"]) if pos is False else pos, z.get("till") or {}
        if pos is None or till.get("cb") != pos["cb"]:
            return z["rounds"]
        return till["rnd"] - pos["rnd"] + (1 if pos["turn"] < pos["idx"].get(till["who"], 0) else 0)

    base_scan = K.aoe_scan

    def scan(m, c=None):
        """Бой начался — срок пошёл; вышел — зона исчезает."""
        m = base_scan(m, c)
        db, zs = get_db(), [(r, jload(r["props"])) for r in K.aoe_rows(m["id"]) if '"rounds"' in r["props"]]
        pos = where(m["campaign_id"], m["id"]) if zs else None
        if pos is None:
            return m
        changed = False
        for r, p in zs:
            z = p.get("zone") or {}
            if not z.get("rounds") or z.get("conc"):
                continue
            if (z.get("till") or {}).get("cb") != pos["cb"]:
                z["till"] = {"cb": pos["cb"], "rnd": pos["rnd"] + z["rounds"], "who": pos["who"]}
                changed = bool(db.execute("UPDATE vtt_shapes SET props = ? WHERE id = ?", (json.dumps(p, ensure_ascii=False), r["id"])).rowcount) or changed
            elif left(m, p, pos) <= 0 and db.execute("DELETE FROM vtt_shapes WHERE id = ?", (r["id"],)).rowcount:
                K.write_op(m, "note", [], {f"s{r['id']}": dict(r)}, {f"s{r['id']}": None}, f"⚠ Зона «{p.get('name') or 'область'}» исчезла: вышел срок")
                changed = True
        if not changed:
            return m
        K.aoe_forget(m["id"])
        db.commit()
        return db.execute("SELECT * FROM campaign_maps WHERE id = ?", (m["id"],)).fetchone()

    K.aoe_scan, K.zone_left = scan, left

    # ---------------- что делает зона ----------------
    def caster(cid, key, sid):
        """Заклинатель сейчас: Сл его заклинаний, уровень, на чём сосредоточен и каким кругом."""
        out = {"dc": None, "level": 1, "slot": None, "conc": "", "there": False}
        kind, _, ref = key.partition(":")
        if kind not in ("pc", "npc", "en") or not ref.isdigit():
            return out
        if kind == "en":
            row = get_db().execute("SELECT state FROM combatants WHERE id = ?", (int(ref),)).fetchone()
            st = a.tracker.normalize(jload(row["state"])) if row else None
        else:
            st = a.load_char_state(int(ref)) if kind == "pc" else a.load_npc_state(int(ref))
        if st is None:
            return out
        conc = st.get("conc") or {}
        out.update(there=True, conc=(conc.get("spell") or "").lower(), slot=conc.get("lvl"))
        if key.startswith("pc:"):
            ch = next(iter(a.load_characters("c.id = ?", (int(key[3:]),))), None)
            if ch:
                nums = hero_gifts.nums(ch["calc"], sid) if sid else None
                out.update(dc=(nums or ch["calc"].get("spell") or {}).get("dc"), level=ch["calc"]["level"])
        else:
            out["dc"] = (a.actor_options(key, cid).get("spell_attack") or {}).get("dc")
        return out

    def rule(m, p, when=""):
        """Что делает зона: когда, спасбросок и Сл, урон, половина, состояние. Правка Мастера — поверх чисел заклинания.
        when — числа именно этого срабатывания: у «Голода Хадара» начало и конец хода разные."""
        sid, sp = p.get("sp") or "", D.SPELLS_BY_ID.get(p.get("sp") or "")
        out = {"when": [], "ab": "", "dc": None, "dice": "", "dt": "", "half": False, "cond": "", "foes": False, "opt": None, "live": True}
        if sp:
            n = (a.spell_numbers(sid) or {}).get("data") or {}
            more = RULES.get(sid) or {"when": () if sid in QUIET else derive(sp.get("desc"))}
            who = caster(m["campaign_id"], p.get("actor") or "", sid)
            more = dict(more, **(more.get("at") or {}).get(when, {}))
            out.update(when=[w for w in WHEN if w in more["when"]], ab=n.get("save") or "", dc=who["dc"], dice=n.get("dmg") or "", dt=n.get("dt") or "", half=bool(n.get("half")),
                       cond=n.get("cond") or "")
            out.update({k: more[k] for k in ("ab", "dice", "dt", "half", "foes", "exh", "held", "ground") if k in more})
            slot = who["slot"] if who["conc"] == sp["name"].lower() else None
            out["dice"] = SN.dice_at(dict(n, dmg=out["dice"]), sp["level"], slot, who["level"])["dmg"]
            if out["cond"]:
                out["opt"] = (n.get("crounds"), None, {"ab": n.get("resave") or out["ab"], "dc": who["dc"], "when": "end" if n["again"] is True else n["again"]}
                              if n.get("again") and who["dc"] and (n.get("resave") or out["ab"]) else None)
            if (p.get("zone") or {}).get("conc") and who["there"] and who["conc"] != sp["name"].lower():
                out["live"] = False          # концентрация уже потеряна, зону вот-вот уберёт опрос поля
        mine = (p.get("zone") or {}).get("do") or {}
        out.update(mine)
        if mine.get("cond") is not None:
            out["opt"] = None
        return out

    def ready(d):
        """Хватает ли чисел, чтобы спросить самому."""
        return bool(d["live"] and (d["ab"] and d["dc"] or not d["ab"] and (d["dice"] or d["cond"])))

    def words(d):
        """«вход и начало хода · ТЕЛ, Сл 15 · 2к10 излучением, спасся — половина»."""
        when = [WHEN[w] for w in WHEN if w in d["when"]]
        dmg = " ".join(x for x in (SN.spaced(d["dice"]), CR.DTYPE_IN.get(d["dt"], "урона")) if x) if d["dice"] else ""
        cond = (D.CONDITIONS_BY_ID.get(d["cond"]) or {}).get("name", "").lower()
        return " · ".join(x for x in (
            " и ".join([", ".join(when[:-1]), when[-1]] if len(when) > 1 else when),
            (f"{AB_SHORT[d['ab']]}, Сл {d['dc']}" if d["dc"] else f"{AB_SHORT[d['ab']]}, Сл не указана") if d["ab"] else "без спасброска" if when else "",
            dmg + (", спасся — половина" if dmg and d["ab"] and d["half"] else ""), ("провал: " if d["ab"] else "") + cond if cond else "") if x)

    def info(m, r):
        """Плашке области у Мастера: что делает зона словами и по полям."""
        p = jload(r["props"])
        if not p.get("zone"):
            return {}
        d = rule(m, p)
        return {"rule": {**{k: d[k] for k in ("when", "ab", "dc", "dice", "dt", "half", "cond", "foes")}, "line": words(d), "ok": not d["when"] or ready(d),
                         "split": bool((RULES.get(p.get("sp")) or {}).get("at")) and not p["zone"].get("do")}}

    def edit(m, p, f):
        """Мастер задал сам: когда, спасбросок, урон, состояние, срок. None — всё хорошо, иначе — что исправить."""
        z = p["zone"]
        if f.get("rounds") is not None:
            n = f.get("rounds", type=int)
            if n is None or not 0 <= n <= MAX_ROUNDS:
                return f"Срок — от 1 до {MAX_ROUNDS} раундов, 0 — без срока."
            z.pop("till", None)
            z["rounds"] = n
            if not n:
                z.pop("rounds")
        if f.get("do") is not None:
            try:
                raw = json.loads(f.get("do") or "{}")
                raw["dc"] = int(raw["dc"]) if str(raw.get("dc") or "").strip() else None
            except (ValueError, TypeError, AttributeError):
                return "Не удалось прочитать правку зоны."
            dice = re.sub(r"\s+", "", str(raw.get("dice") or "")).lower().replace("d", "к")
            if dice and not re.fullmatch(HB.DICE_RE, dice):
                return "Урон — костями или числом: 8к6, 2к10+4, 15."
            if raw["dc"] is not None and not 1 <= raw["dc"] <= 40:
                return "Сл спасброска: от 1 до 40."
            new = {"when": [w for w in WHEN if w in (raw.get("when") or [])], "ab": raw.get("ab") if raw.get("ab") in AB_NAME else "", "dc": raw["dc"], "dice": dice,
                   "dt": raw.get("dt") if raw.get("dt") in CR.DTYPE_RU else "", "half": bool(raw.get("half")), "foes": bool(raw.get("foes")),
                   "cond": raw.get("cond") if raw.get("cond") in D.CONDITIONS_BY_ID else ""}
            own = rule(m, dict(p, zone=dict(z, do={})))          # хранится только то, что отличается от заклинания: остальное растёт вместе с ним
            if new["dc"] is None:
                new["dc"] = own["dc"]
            z["do"] = {k: v for k, v in new.items() if v != own[k]}
            if not z["do"]:
                z.pop("do")
        return None

    K.zone_info, K.zone_edit = info, edit

    # ---------------- кто внутри ----------------
    def zones(m, t):
        """Зоны поля, кроме той, что ездит с этой же фишкой: [(строка, props, фигура)]."""
        for r in K.aoe_rows(m["id"]):
            p = jload(r["props"])
            if p.get("zone") and not p.get("gone") and not p.get("proposed") and p.get("at") != t["id"] and not (p.get("at_key") and p["at_key"] == t["actor"]):
                yield r, p, jload(r["geom"])

    def along(m, s, p, t, cells):
        """Для каждой клетки пути: в зоне ли фишка, когда стоит на ней."""
        gd = K.gdict(m)
        if gd["type"] != "square":
            cut = K.aoe_slice(m, s, p, t)
            return [cut is not None and G.aoe_has(G.aoe_px(gd, cut), *G.cell_center(gd, c)) for c in cells]
        zone, (cx, cy) = K.aoe_cells_at(m, s, p, t), G.cell_of(gd, t["x"], t["y"])
        offs = [(x - cx, y - cy) for x, y in G.space_cells(gd, t["x"], t["y"], t["size"])]
        return [any((c[0] + dx, c[1] + dy) in zone for dx, dy in offs) for c in cells]

    def here(m, t):
        """Клетка, где фишка стоит; без квадратной сетки зоны меряют по её середине."""
        gd = K.gdict(m)
        return G.cell_of(gd, t["x"], t["y"])

    def stands(m, s, p, t):
        gd = K.gdict(m)
        if gd["type"] == "square":
            return along(m, s, p, t, [here(m, t)])[0]
        cut = K.aoe_slice(m, s, p, t)
        return cut is not None and G.aoe_has(G.aoe_px(gd, cut), t["x"], t["y"])

    def spared(m, p, d, t, inf):
        """Кого зона не трогает: мёртвых, свою сторону у «Духовных стражей», летящих над тем, что на полу."""
        live = (inf.get(t["actor"]) or {}).get("live") or {}
        if t["actor"].split(":")[0] not in ("pc", "npc", "en") or live.get("dead"):
            return True
        if d["foes"]:
            own = get_db().execute("SELECT side FROM vtt_tokens WHERE map_id = ? AND actor = ?", (m["id"], p.get("actor") or "")).fetchone()
            if t["actor"] == p.get("actor") or t["side"] == (own["side"] if own else "ally" if (p.get("actor") or "").split(":")[0] in ("pc", "npc") else ""):
                return True
        return bool(d.get("ground")) and bool(K.budget(t, inf, K.move_state(t, K.play_context(m)))["over"])

    # ---------------- просьбы ----------------
    def open_ones(cid, status="open"):
        return [(r["id"], r["status"], z) for r in get_db().execute("SELECT id, status, data FROM group_saves WHERE campaign_id = ? AND data LIKE '%\"zone\": {%' ORDER BY id DESC LIMIT 80", (cid,))
                for z in [jload(r["data"]).get("zone") or {}] if status in ("", r["status"])]

    def fire(m, r, p, d, toks, when, tail=""):
        """Просьба готова: спасбросок или урон сразу всем, кого зона задела одним и тем же → номер."""
        cid, pos = m["campaign_id"], where(m["campaign_id"])
        who = p.get("actor") or ""
        name = p.get("name") or "Зона"
        gid, _ = a.group_save_create(
            cid, who, a.mark_pub(cid, who) if who and K.actors(cid, "gm")["info"].get(who) else "", f"{name}: {tail or WHEN[when]}", d["ab"] or "con", d["dc"] or 0, d["half"], [], "", d["cond"],
            [t["actor"] for t in toks], True, spell=bool(p.get("sp")), cond_opt=d["opt"], exh=d.get("exh") or 0, nosave=not d["ab"],
            need=[{"dice": d["dice"], "dt": d["dt"]}] if d["dice"] else (), area=r["id"],
            zone={"s": r["id"], "t": [t["id"] for t in toks], "w": when, "n": [pos["cb"], pos["rnd"], pos["turn"]] if pos else None})
        return gid

    def tell(p, d):
        """Игроку — чем его задело, если бросать ему нечего."""
        return {"name": p.get("name") or "Зона", "dmg": "" if d["ab"] or not d["dice"] else f"{SN.spaced(d['dice'])} {CR.DTYPE_IN.get(d['dt'], 'урона')}"}

    def ask(m, hit, when, tail=""):
        """hit: [(строка, props, числа, фишка)] — одинаковое складывается в одну просьбу → {ключ истории: просьба}, [что показать]."""
        groups, keys, said = {}, [], []
        for r, p, d, t in hit:
            groups.setdefault((r["id"], d["ab"], d["dice"], tail or t["id"] * (when == "step")), (r, p, d, []))[3].append(t)
        for r, p, d, toks in groups.values():
            keys.append(f"z{fire(m, r, p, d, toks, when, tail)}")
            said.append(tell(p, d))
        return keys, said

    def fits(m, p, when, t, inf):
        """Числа срабатывания, если зона должна спросить сама, иначе None."""
        d = rule(m, p, when)
        return d if when in d["when"] and ready(d) and not spared(m, p, d, t, inf) else None

    def been(cid, sid, t):
        """В этот ход фишка в зону уже входила (вне боя — просьба ещё открыта)."""
        pos = where(cid)
        now = [pos["cb"], pos["rnd"], pos["turn"]] if pos else None
        return any(z.get("s") == sid and z.get("w") == "enter" and t["id"] in z.get("t", ()) and (z.get("n") == now if now else st == "open")
                   for _, st, z in open_ones(cid, "") if st != "cancelled")

    def steps(m, t, cells):
        """Зоны на пути: [(строка, props, вошёл ли, клеток внутри)]."""
        out = []
        for r, p, s in zones(m, t):
            inn = along(m, s, p, t, cells)
            if any(inn[1:]):
                out.append((r, p, any(b and not w for w, b in zip(inn, inn[1:])), sum(inn[1:])))
        return out

    def enter(m, c, moves, jump=False):
        """Фишки прошли: moves — [(фишка до хода, клетки пути)]. jump — «Без счёта»: толчок и телепорт в бою считаются входом по тому,
        где фишка оказалась; вне боя это расстановка."""
        keys, said = [], []
        if not on(c) or not any(jload(r["props"]).get("zone") for r in K.aoe_rows(m["id"])):
            return {}, said
        if jump and where(m["campaign_id"], m["id"]) is None:
            return {}, said
        inf, hit, ft, walked = K.actors(m["campaign_id"], "gm")["info"], [], m["grid_ft"] or 5, []
        for t, cells in moves:
            for r, p, came, n in steps(m, t, [cells[0], cells[-1]] if jump else cells):
                d = fits(m, p, "step", t, inf) if not jump else None
                if d:
                    walked.append((r, p, dict(d, dice=SN.grow(d["dice"], times=max(1, n * ft // 5))), t, n * ft))
                d = fits(m, p, "enter", t, inf) if came and not been(m["campaign_id"], r["id"], t) else None
                if d:
                    hit.append((r, p, d, t))
        for r, p, d, t, far in walked:
            k, w = ask(m, [(r, p, d, t)], "step", f"{far} фт. внутри")
            keys, said = keys + k, said + w
        k, w = ask(m, hit, "enter")
        return {x: 1 for x in keys + k}, said + w

    def rise(m, c, t, to):
        """Сменил высоту: поднялся в область или опустился в неё — тоже вход."""
        if not on(c) or to == t["elev"]:
            return {}, []
        inf, hit = K.actors(m["campaign_id"], "gm")["info"], []
        for r, p, s in zones(m, t):
            if not stands(m, s, p, t) and stands(m, s, p, dict(t, elev=to)):
                d = fits(m, p, "enter", dict(t, elev=to), inf) if not been(m["campaign_id"], r["id"], t) else None
                if d:
                    hit.append((r, p, d, t))
        keys, said = ask(m, hit, "enter")
        return {x: 1 for x in keys}, said

    def hints(m, cells, t, jump=False):
        """Словами — о зонах, которые не спросят сами: Мастер выключил, не хватает чисел, у заклинания свой порядок."""
        out, ft, inf = [], m["grid_ft"] or 5, None
        ends = {r["id"] for r, _, came, _ in steps(m, t, [cells[0], cells[-1]]) if came} if jump and where(m["campaign_id"], m["id"]) else set()
        for r, p, came, n in steps(m, t, cells):
            inf = K.actors(m["campaign_id"], "gm")["info"] if inf is None else inf
            if on(a.get_campaign(m["campaign_id"])) and (r["id"] in ends and fits(m, p, "enter", t, inf) if jump else fits(m, p, "step", t, inf) or came and fits(m, p, "enter", t, inf)):
                continue
            name, text = p.get("name") or "зона", p["zone"].get("text", "")
            out.append((f"вошёл в зону «{name}»" if came else f"идёт в зоне «{name}»") + f", {n * ft} фт. внутри" + (f": {text}" if text else ""))
        return out

    K.zone_enter, K.zone_rise, K.zone_hints = enter, rise, hints

    def restore(m, key, way):
        """Ход фишки отменили — просьба уходит вместе с ним, повторили — возвращается. Уже применённую не трогаем."""
        was, now = ("open", "cancelled") if way == "undo" else ("cancelled", "open")
        if get_db().execute("UPDATE group_saves SET status = ? WHERE id = ? AND campaign_id = ? AND status = ?", (now, int(key[1:]), m["campaign_id"], was)).rowcount:
            a.bump(m["campaign_id"])

    K.zone_restore = restore

    # ---------------- начало и конец хода ----------------
    def turn(row, when):
        cid = a.row_camp(row)
        if cid is None or a.defeated_info(row) is not None or not on(a.get_campaign(cid)):
            return
        db, key = get_db(), a.row_key(row)
        for t in db.execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ? AND EXISTS "
                            "(SELECT 1 FROM vtt_shapes s WHERE s.map_id = t.map_id AND s.layer = 'aoe' AND s.props LIKE '%\"zone\"%')", (cid, key)).fetchall():
            m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (t["map_id"],)).fetchone()
            K.aoe_follow(m)
            inf, pos, hit = K.actors(cid, "gm")["info"], where(cid, m["id"]), []
            for r, p, s in zones(m, t):
                n = left(m, p, pos)
                if n is not None and n <= 0 or not stands(m, s, p, t):
                    continue
                d = fits(m, p, when, t, inf)
                if d and d.get("held") in ((a.combat_creature(key, cid) or {}).get("conds") or ()) and when == "start":
                    d = dict(d, ab="", cond="", opt=None)          # уже опутан щупальцами: урон без спасброска
                if d:
                    hit.append((r, p, d, t))
            ask(m, hit, when)

    base_prompts = a.add_turn_prompts

    def add_turn_prompts(prompts, row, when, chars, npc_names):
        base_prompts(prompts, row, when, chars, npc_names)
        turn(row, when)

    a.add_turn_prompts = add_turn_prompts

    base_restore = a.restore_snapshot

    def restore_snapshot(dump, *more, **kw):
        """Отмена вернула бой на прошлый ход — просьбы, которые завела смена хода, уходят; повтор — возвращаются."""
        spot = lambda: [(r["campaign_id"], [r["id"], r["round"], r["turn"]]) for r in get_db().execute("SELECT * FROM combats")]  # noqa: E731
        was = dict(spot())
        out = base_restore(dump, *more, **kw)
        for cid, now in spot():
            old = was.get(cid)
            if not old or old[0] != now[0] or old == now:
                continue
            for gid, st, z in open_ones(cid, ""):
                n = z.get("n")
                if not n or n[0] != now[0]:
                    continue
                if now < old and st == "open" and (n > now or n == now and z["w"] in ("start", "end")):
                    mark(gid, "cancelled", 1)
                elif now > old and st == "cancelled" and z.get("u") and n < now:
                    mark(gid, "open", 0)
        return out

    def mark(gid, status, u):
        db = get_db()
        d = jload(db.execute("SELECT data FROM group_saves WHERE id = ?", (gid,)).fetchone()["data"])
        d["zone"]["u"] = u
        db.execute("UPDATE group_saves SET status = ?, data = ? WHERE id = ?", (status, json.dumps(d, ensure_ascii=False), gid))

    a.restore_snapshot = restore_snapshot
