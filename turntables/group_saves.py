"""Спасброски по области и «Легендарное сопротивление» (1.19).

Одна цепочка: заклинание, умение или ловушка со спасброском → у героев-целей окно «Спасбросок ЛОВ Сл 15» (бонус уже
посчитан, игрок вписывает к20), Мастер видит таблицу целей: герои заполняются сами, броски врагов он вписывает в строку
(или «Все враги — провал»). Сайт сам считает итог: полный урон или половина, «Увёртливость» (0 или половина), укрытие
(+2 / +5 к спасброску Ловкости), автоматический провал (паралич, ошеломление, без сознания, окаменение — для СИЛ и ЛОВ),
сопротивления цели. «Применить» наносит урон и ставит состояния всем сразу. У врага с «Легендарным сопротивлением»
рядом с провалом — «Превратить в успех (2/3)».

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, flash, request

from turntables import auras
from turntables import combat_rules as CR
from turntables import multiclass as MC
from turntables import spell_adds
from turntables import subclass_mech as SM
from turntables import subclass_triggers

SCHEMA = """
CREATE TABLE IF NOT EXISTS group_saves (         -- спасброски по области: цели, броски, итог
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'open',      -- open | applied | cancelled
    created_at  TEXT NOT NULL
);
"""
AB_NAME = {"str": "Силы", "dex": "Ловкости", "con": "Телосложения", "int": "Интеллекта", "wis": "Мудрости", "cha": "Харизмы"}
AB_SHORT = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
AUTO_FAIL = {"paralyzed": "парализован", "stunned": "ошеломлён", "unconscious": "без сознания", "petrified": "окаменел"}


def legendary_max(mon):
    """«Легендарное сопротивление (3/день)» из статблока → 3; нет — 0."""
    for t in (mon or {}).get("traits") or []:
        if "Легендарное сопротивление" in (t.get("n") or "") or "Legendary Resistance" in (t.get("en") or ""):
            m = re.search(r"(\d+)", (t.get("u") or "") + " " + (t.get("n") or ""))
            return int(m.group(1)) if m else 3
    return 0


def magic_resistant(mon):
    return any("Сопротивление магии" in (t.get("n") or "") or "Magic Resistance" in (t.get("en") or "") for t in (mon or {}).get("traits") or [])


def evasion(calc):
    return max(MC.lv(calc, "rogue", "Увёртливость"), MC.lv(calc, "monk", "Увёртливость")) >= 7


def evade(calc):
    """Спасброски, где половина урона превращается в ноль, кроме Ловкости «Увёртливости»: «Истинная выдержка» — Телосложение."""
    return [x for x in ((calc or {}).get("fx") or {}).get("evasion") or []]


def outcome(row, gs):
    """Урон по строке до защит цели: (сколько из каждой части, текст причины)."""
    ok = row.get("ok")
    if ok is None:
        return None, ""
    full = spell_adds.grown(gs.get("parts") or [], row.get("more"))          # «Сияющая душа»: прибавка только этой цели
    if gs.get("nosave"):
        return full, ""
    if ok and gs.get("keep"):
        return full, "урон и при успехе"
    if row.get("evasion") and gs["ab"] == "dex" and gs.get("half"):
        if ok:
            return [dict(p, n=0) for p in full], "Увёртливость: успех — без урона"
        return [dict(p, n=p["n"] // 2) for p in full], "Увёртливость: провал — половина"
    ev = next((x for x in row.get("evade") or () if x["ab"] == gs["ab"]), None) if gs.get("half") else None
    if ev:
        return [dict(p, n=0 if ok else p["n"] // 2) for p in full], f"{ev['name']}: " + ("успех — без урона" if ok else "провал — половина")
    if ok:
        return ([dict(p, n=p["n"] // 2) for p in full], "успех — половина") if gs.get("half") else ([dict(p, n=0) for p in full], "успех — без урона")
    return full, "провал — полный урон"


def with_react(total, r):
    """Урон строки после реакций: вдвое меньше, меньше на выпавшее («Успокоить боль»), весь — союзнику («Аура защитника»)."""
    return 0 if r.get("taken") else max(0, (total // 2 if r.get("halved") else total) - int(r.get("reduce") or 0))


def source(gs):
    """Чем нанесён урон, для реакций: у ловушки и погоды существа нет — key пустой."""
    return {"key": gs.get("actor") or "", "name": gs.get("actor_name") or "", "spell": gs.get("sp") or "", "magic": bool(gs.get("spell"))}


def install(a):
    app, get_db = a.app, a.get_db

    def swayed(c, ab, cid):
        """Что меняет спасбросок существа без листа героя: (преимущество, помеха, прибавка). Опутанный бросает Ловкость с помехой,
        истощение 3 и выше даёт помеху всем спасброскам, «Ускорение» — преимущество Ловкости, «Замедление» — −2 к ней.
        У героя всё это уже посчитал лист (app.check_sheet)."""
        st = c["st"]
        sped = {e.get("key") for e in a.live_ac(st, cid)} if ab == "dex" else set()
        dis = [f"Истощение {st['exhaustion']}"] if (st.get("exhaustion") or 0) >= 3 else []
        if ab == "dex" and "restrained" in c["conds"]:
            dis.append(a.dnd_data.CONDITIONS_BY_ID["restrained"]["name"])
        return ["Ускорение"] if "haste" in sped else [], dis, -2 if "slow" in sped else 0

    def react(cid, gid, gs):
        """Итог спасброска героя известен — окно реакции: «Мгновенное сопротивление», «Поглощение стихий» (turntables/reactions.py)."""
        for r in gs["rows"]:
            if r.get("ok"):
                a.saved_ask(cid, gs, r)
            if r.get("ok") is not None and gs.get("parts"):          # враги отсеются сами: hurt_offers спрашивает за героев, НПС и спутников
                a.hurt_save(cid, gid, gs, r, outcome(r, gs)[0])

    def load(gid, cid=None):
        row = get_db().execute("SELECT * FROM group_saves WHERE id = ?" + (" AND campaign_id = ?" if cid else ""),
                               (gid, cid) if cid else (gid,)).fetchone()
        if row is None:
            abort(404)
        return row, json.loads(row["data"] or "{}")

    def store(gid, data):
        get_db().execute("UPDATE group_saves SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), gid))

    def row_total(r, gs):
        if r.get("d") is None:
            return None
        return r["d"] + (r.get("bonus") or 0) + (r.get("plus") or 0) + (r.get("extra") or 0) + (r.get("cover") or 0 if gs["ab"] == "dex" else 0)

    def judge(r, gs):
        if r.get("auto_fail"):
            r["ok"] = False
        elif r.get("forced") is not None:
            r["ok"] = r["forced"]
        elif r.get("d") is not None:
            r["ok"] = row_total(r, gs) >= gs["dc"]
        else:
            r["ok"] = None
        if r.get("lr_used"):
            r["ok"] = True

    def create(cid, actor_key, actor_name, label, ab, dc, half, parts, dtype_all, cond, target_keys, magical, spell=False, cover=None, sp="",
               cond_opt=None, exh=0, mark=None, reap=0, keep=False, nosave=False, need=(), tweak=None, ext=False, slay=None, leech=False, area=None, worse=None, zone=None, won=None):
        """Новая просьба о спасброске для целей; возвращает (id, строка для лога).
        cond_opt — (раунды, «до хода», повторный спасбросок) состояния из окна «Действие»: при провале оно ляжет с ними.
        exh — сколько уровней истощения при провале (таблицы случайностей: «Ледяной ветер»).
        mark — метка на цели при провале (умение подкласса: «Изгнание нечистого», turntables/subclass_mech.py);
        reap — сколько лечит заклинателя «Мрачная жатва», если заклинание кого-то убьёт (turntables/subclass_triggers.py);
        keep — урон и при успехе (спасбросок только от состояния); nosave — ловушка без спасброска: урон и состояние всем целям;
        need — урон, который ещё не бросали: [{dice: «2к6», dt: «bludg»}] — Мастер впишет выпавшее рядом с «Применить»
        (осложнения погони, turntables/chase_tables.py); число вместо костей сразу идёт в урон.
        tweak — {цель: {"ok": сама проходит спасбросок, "dis": помеха}} и ext — сроки вдвое: метамагия (turntables/metamagic.py).
        slay — провал убивает: {"why": что записать, "dt": вид урона для сцены, "item": вещь, что тратит на смерть заряд} («Вор девяти жизней»),
        "dread": {"rounds", "until"} — а успех пугает («Булава распада»);
        leech — половину прошедшего урона атакующий вернёт хитами («Жезл величественной мощи»);
        won — метка тому, кто устоял (того же вида, что mark): «Образ дракона» его больше не берёт;
        zone — какая зона спросила, кого и когда (turntables/vtt_zones.py);
        area — область на поле (turntables/vtt_saves.py): укрытие от неё прибавится само, а после «Применить» мгновенная область исчезнет."""
        db = get_db()
        if nosave:
            ab, dc, half, keep = "con", 0, False, False
        if area and ab == "dex" and cover is None:
            cover = a.vtt_area_cover(cid, area)
        rows = []
        for tkey in target_keys:
            c = a.combat_creature(tkey, cid)
            if c is None:
                continue
            r = {"key": tkey, "name": c["name"], "kind": c["kind"], "bonus": None, "d": None, "ok": None, "cover": auras.rest_cover(cid, tkey, (cover or {}).get(tkey, 0)),
                 "evasion": False, "adv": "", "auto_fail": "", "lr_max": 0, "lr_used": False}
            if c["kind"] == "pc":
                chk = a.check_lookup(c["ch"], f"sv:{ab}")
                r.update(bonus=chk["bonus_n"] if chk else 0, owner=c["owner"], hero_id=c["ch"]["id"], evasion=evasion(c["calc"]), evade=evade(c["calc"]),
                         adv="; ".join((chk or {}).get("adv") or []), hint=auras.hint(c["ch"], ab, full=True), own_hint=auras.hint(c["ch"], ab))
                if (chk or {}).get("dis"):             # опутан, истощение 3 и выше: лист это знает — и окно спасброска тоже
                    r["dis"] = "; ".join(chk["dis"])
                strike = subclass_triggers.counter(cid, c["calc"], tkey, actor_key)          # «Контратака убийцы»
                if strike and not nosave:
                    r["counter"] = 1
                    r.update({k: "; ".join(x for x in (r.get(k), strike) if x) for k in ("hint", "own_hint")})
                calm = subclass_triggers.peace_resist(cid, tkey, actor_key)          # «Эмиссар искупления»
                if calm:
                    r["resist"] = calm
            elif c.get("pal") or c.get("sb"):          # НПС отряда, спутник, враг: у своих — с аурами героев рядом
                n, aura = auras.creature_save(cid, tkey, c.get("sb"), ab)
                r.update(bonus=n, plus=aura["n"] if n is None else 0, adv="; ".join(aura["adv"]), hint=auras.hint(c.get("pal"), ab))
                if c.get("sidekick"):                  # напарник: спасбросок бросает игрок, который его ведёт
                    r.update(owner=c["sidekick"]["lead"], evasion=c["sidekick"]["evasion"], own_hint=r["hint"])
            if c["kind"] != "pc":
                up, down, minus = swayed(c, ab, cid)
                r["adv"] = "; ".join(x for x in [r["adv"]] + up if x)
                if down:
                    r["dis"] = "; ".join(down)
                if minus:
                    r.update({"bonus" if r["bonus"] is not None else "plus": (r["bonus"] if r["bonus"] is not None else r.get("plus") or 0) + minus,
                              "hint": "; ".join(x for x in (r.get("hint"), f"Замедление {minus}".replace("-", "−")) if x)})
            ward = auras.ward(c.get("ch") or c.get("pal"), cond) if cond else None          # «Аура храбрости»: провал есть, а испуга нет
            if ward:
                says = f"{ward['name']}: состояние не действует" + ("" if ward["sure"] else f", {ward['near']}")
                r.update({k: "; ".join(x for x in (r.get(k), says) if x) for k in ("hint", "own_hint")})
            if c["kind"] == "en" and c.get("mon"):
                if spell and magic_resistant(c["mon"]):
                    r["adv"] = "; ".join(x for x in (r["adv"], "Сопротивление магии: с преимуществом") if x)
                lmax = legendary_max(c["mon"])
                if lmax:
                    extra = json.loads(c["row"]["extra"] or "{}")
                    r.update(lr_max=lmax, lr_left=max(0, lmax - int(extra.get("lr_used", 0))))
            if nosave:
                r.update(auto_fail="без спасброска", lr_max=0, adv="")
            if ab in ("str", "dex"):
                bad = [w for k, w in AUTO_FAIL.items() if k in c["conds"]]
                if bad:
                    r["auto_fail"] = "автоматический провал: " + bad[0]
            if r["auto_fail"]:
                r.pop("dis", None)              # бросать нечего — и помехе не к чему
            if "dodge" in {m["k"] for m in c["marks"]} and ab == "dex":
                r["adv"] = "; ".join(x for x in (r["adv"], "Уклонение: с преимуществом") if x)
            t = (tweak or {}).get(tkey) or {}
            if t.get("ok") and not r["auto_fail"]:
                r.update(forced=True, spared=True, adv=f"{t['ok']}: успех")
            if t.get("dis"):
                r["dis"] = "; ".join(x for x in (r.get("dis"), t["dis"]) if x)
            if t.get("more"):
                r["more"] = t["more"]
            weak = next((m for m in c["marks"] if m.get("sp") == "eldritch_strike" and m.get("src") == actor_key), None) if spell and not nosave else None
            if weak:          # «Мистический удар»: помеха одному спасброску, метка на этом кончается
                r["dis"] = "; ".join(x for x in (r.get("dis"), "Мистический удар") if x)
                subj = a.subject_by_key(tkey, cid, a.g.get("snap_last") or a.Snapshot())
                a.marks_mod.remove(subj[0], weak["id"])
                subj[2]()
            judge(r, {"ab": ab, "dc": dc})
            rows.append(r)
        data = {"actor": actor_key, "actor_name": actor_name, "label": label, "ab": ab, "dc": dc, "half": bool(half),
                "parts": [dict({"n": p["n"], "dt": p["dt"]}, **({"thru": p["thru"]} if p.get("thru") else {})) for p in parts], "dtype": dtype_all, "cond": cond, "magical": bool(magical), "rows": rows,
                "sp": sp or "", "spell": bool(spell)}       # заклинание: «Порча», «Поражение», «Распад»… (turntables/spell_effects.py)
        if worse:
            data["worse"] = worse
        if cond and cond_opt:
            data["cond_opt"] = dict(zip(("rounds", "until", "save", "conc"), cond_opt))          # conc — чья концентрация держит состояние
        if exh:
            data["exh"] = int(exh)
        if mark:
            data["mark"] = mark
        if won:
            data["won"] = won
        if reap:
            data["reap"] = int(reap)
        if keep:
            data["keep"] = True
        if slay:
            data["slay"] = slay
        if leech:
            data["leech"] = True
        if area:
            data["area"] = area
        if zone:
            data["zone"] = zone
        if ext:
            data["ext"] = True
        if nosave:
            data["nosave"] = True
        for p in need:
            if str(p["dice"]).strip().isdigit():
                data["parts"].append({"n": int(p["dice"]), "dt": p["dt"]})
            else:
                data.setdefault("need", []).append({"dice": p["dice"], "dt": p["dt"]})
        if need and not dtype_all:
            data["dtype"] = ", ".join(dict.fromkeys(CR.DTYPE_RU[p["dt"]] for p in need if p["dt"] in CR.DTYPE_RU))
        gid = db.execute("INSERT INTO group_saves (campaign_id, data, created_at) VALUES (?, ?, ?)",
                         (cid, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        react(cid, gid, data)
        store(gid, data)
        a.bump(cid)
        hid = a.hidden_combatants(cid)          # в общей строке спрятанные на поле не названы; в окне Мастера — как есть
        text = ("без спасброска: " if nosave else f"спасбросок {AB_SHORT[ab]} Сл {dc}: ") + ", ".join(a.veiled_name(cid, r["key"], r["name"], hid) for r in rows)
        return gid, text

    a.group_save_create = create

    def counter_hit(cid, hkey, foe, notes):
        """«Контратака убийцы»: герой попал по тому, чей спасбросок ещё не бросил, — спасбросок успешен."""
        for row in get_db().execute("SELECT * FROM group_saves WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,)).fetchall():
            gs = json.loads(row["data"] or "{}")
            for r in gs.get("rows") or ():
                if gs.get("actor") == foe and r["key"] == hkey and r.get("counter") and r.get("ok") is None:
                    r.update(forced=True, adv="Контратака убийцы: успех")
                    judge(r, gs)
                    react(cid, row["id"], gs)
                    store(row["id"], gs)
                    notes.append(f"{r['name']}: «Контратака убийцы» — спасбросок ({gs['label']}) успешен.")

    a.group_save_counter = counter_hit

    def view(cid):
        """Открытые спасброски кампании для Мастера: строки с итогом и уроном после защит цели."""
        out = []
        for row in get_db().execute("SELECT * FROM group_saves WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,)):
            gs = json.loads(row["data"] or "{}")
            for r in gs["rows"]:
                judge(r, gs)
                r["total"] = row_total(r, gs)
                parts, why = outcome(r, gs)
                r["why"] = "; ".join([why] + [f"«{x['name']}»: +{x['n']}" for x in r.get("more") or () if why and any(p["n"] for p in parts)])
                r["dmg"] = None
                if parts is not None and gs.get("parts"):
                    d = a.target_damage(cid, r["key"], [dict(p, dts=[p["dt"]], ru="") for p in parts], gs.get("magical"), extra=r.get("resist") or (), spell=gs.get("spell"))
                    r["dmg"] = with_react(d["total"] if d else sum(p["n"] for p in parts), r)
                    r["dmg_text"] = d["text"] if d and d["changed"] else ""
                asks = [get_db().execute("SELECT target, data FROM reaction_asks WHERE id = ? AND status = 'wait'", (i,)).fetchone() for i in r.get("react_asks") or []]
                r["react_wait"] = any(x and x["target"] == r["key"] for x in asks)
                r["react_ally"] = ", ".join(json.loads(x["data"])["name"] for x in asks if x and x["target"] != r["key"])      # решают союзники
            total = " + ".join(f"{p['n']} {CR.DTYPE_IN.get(p['dt'], '')}".strip() for p in gs.get("parts") or [])
            need = [(f"{CR.DTYPE_RU[p['dt']]} урон" if CR.DTYPE_RU.get(p["dt"], "").endswith("й") else f"урон {CR.DTYPE_IN[p['dt']]}" if p["dt"] in CR.DTYPE_IN else "урон")
                    + f", {p['dice']}" for p in gs.get("need") or []]
            out.append(dict(gs, id=row["id"], total=total, need=[n[0].upper() + n[1:] for n in need], ab_short=AB_SHORT[gs["ab"]], pending=sum(1 for r in gs["rows"] if r["ok"] is None),
                            cond_name=a.dnd_data.CONDITIONS_BY_ID[gs["cond"]]["name"] if gs.get("cond") in a.dnd_data.CONDITIONS_BY_ID else ""))
        return out

    app.jinja_env.globals["group_saves_open"] = lambda cid: view(cid) if a.is_admin() else []

    def live_for(uid):
        """Игроку: окна «Спасбросок ЛОВ Сл 15» по его героям, которые ещё не бросали."""
        out = []
        for row in get_db().execute("SELECT * FROM group_saves WHERE status = 'open' ORDER BY id"):
            gs = json.loads(row["data"] or "{}")
            for r in gs["rows"]:
                if r.get("owner") == uid and r.get("d") is None and not r.get("auto_fail") and r.get("forced") is None:
                    out.append({"key": f"gs-{row['id']}-{r['key']}", "type": "gsave", "gid": row["id"], "row": r["key"], "name": r["name"],
                                "hero_id": r.get("hero_id"), "label": gs["label"], "ab": AB_NAME[gs["ab"]], "ab_short": AB_SHORT[gs["ab"]],
                                "dc": gs["dc"], "bonus": r["bonus"] or 0, "hint": r.get("own_hint", ""), "adv": r.get("adv", ""), "dis": r.get("dis", ""), "evasion": r.get("evasion"),
                                "solo": len(gs["rows"]) == 1, "url": a.url_for("group_save_roll", gid=row["id"])})
                    if gs["ab"] == "dex" and r.get("cover"):          # укрытие от точки взрыва: бонус в окне — уже вместе с ним
                        out[-1].update(bonus=out[-1]["bonus"] + r["cover"], label=f"{gs['label']} · укрытие +{r['cover']}")
        return out

    a.group_saves_live = live_for

    @app.route("/gsave/<int:gid>/roll", methods=["POST"])
    @a.login_required
    def group_save_roll(gid):
        """Бросок цели: игрок — за своего героя, Мастер — за любую цель (к20; при преимуществе — два)."""
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        row, gs = load(gid)
        if row["status"] != "open":
            return {"ok": False, "error": "Спасбросок уже применён."}, 409
        r = next((x for x in gs["rows"] if x["key"] == request.form.get("row")), None)
        if r is None:
            abort(404)
        if not a.is_admin():
            c = a.get_campaign(row["campaign_id"])
            if r.get("owner") != a.current_user()["id"] or not a.players_can_act(c):
                abort(403)
        omen = request.form.get("portent", "")
        if omen:                             # «Знамение»: число прорицателя вместо к20 (turntables/portents.py)
            d1, err = a.portent_spend(row["campaign_id"], r["key"], omen, f"спасбросок, {gs['label']}")
            if err:
                db.rollback()
                if request.headers.get("X-Requested-With") == "fetch":
                    return {"ok": False, "error": err}, 409
                flash(err, "error")
                return a.combat_back(row["campaign_id"])
        else:
            try:
                d1 = int(request.form.get("d1", ""))
            except ValueError:
                return {"ok": False, "error": "Впишите, что выпало на к20."}, 400
        if a.is_admin() and request.form.get("total_only") == "1":          # Мастер вписал сразу итог врага
            r.update(d=d1 - (r.get("bonus") or 0) - (r.get("plus") or 0) - (r.get("cover") or 0 if gs["ab"] == "dex" else 0), raw_total=d1)
        else:
            if not 1 <= d1 <= 20:
                return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
            d2 = None if omen else request.form.get("d2", type=int)
            mode = request.form.get("mode") if request.form.get("mode") in ("adv", "dis") and not omen else ""
            d = d1 if not mode or d2 is None else (max(d1, d2) if mode == "adv" else min(d1, d2))
            r.update(d=d, d1=d1, d2=d2, mode=mode, extra=max(-20, min(40, request.form.get("extra", type=int) or 0)), omen=1 if omen else None)
        r.pop("forced", None)
        judge(r, gs)
        react(row["campaign_id"], gid, gs)
        store(gid, gs)
        tot = row_total(r, gs)
        a.log_event(row["campaign_id"], f"🎲 {r['name']}: спасбросок {AB_SHORT[gs['ab']]} ({gs['label']}) — итог {tot}"
                    f" — {'успех' if r['ok'] else 'провал'} (Сл {gs['dc']})", kind="combat", gm_only=True)
        db.commit()
        return a.combat_back(row["campaign_id"])

    @app.route("/gsave/<int:gid>/gm", methods=["POST"])
    @a.admin_required
    def group_save_gm(gid):
        """Мастер: «Все враги — провал», укрытие, «Превратить в успех», поправить итог, «Применить», «Отменить»."""
        db = get_db()
        row, gs = load(gid)
        cid = row["campaign_id"]
        act, key = request.form.get("action", ""), request.form.get("row", "")
        r = next((x for x in gs["rows"] if x["key"] == key), None)
        if row["status"] != "open":
            return a.combat_back(cid)
        if act == "all_fail":
            for x in gs["rows"]:
                if x["kind"] != "pc" and x.get("d") is None and not x.get("spared"):
                    x["forced"] = False
        elif act in ("ok", "fail") and r:
            r["forced"] = act == "ok"
        elif act == "cover" and r:
            r["cover"] = request.form.get("cover", type=int) if request.form.get("cover", type=int) in (0, 2, 5) else 0
        elif act == "lr" and r and r.get("lr_max") and not r.get("lr_used") and r.get("ok") is False:
            cb, crow = a.combat_row_of(cid, key)
            if crow:
                extra = json.loads(crow["extra"] or "{}")
                if int(extra.get("lr_used", 0)) < r["lr_max"]:
                    extra["lr_used"] = int(extra.get("lr_used", 0)) + 1
                    db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(extra), crow["id"]))
                    r.update(lr_used=True, lr_left=r["lr_max"] - extra["lr_used"])
                    a.log_event(cid, f"{r['name']}: Легендарное сопротивление — провал превращён в успех "
                                     f"(осталось {r['lr_left']}/{r['lr_max']})", kind="combat", gm_only=True)
        elif act == "cancel":
            db.execute("UPDATE group_saves SET status = 'cancelled' WHERE id = ?", (gid,))
            for x in gs["rows"]:
                for i in x.get("react_asks") or []:
                    db.execute("UPDATE reaction_asks SET status = 'skipped' WHERE id = ? AND status = 'wait'", (i,))
            a.log_event(cid, f"Спасбросок «{gs['label']}» отменён", kind="combat", gm_only=True)
            db.commit()
            return a.combat_back(cid)
        elif act == "apply":
            if not fill(gs):
                if request.headers.get("X-Requested-With") == "fetch":
                    return {"ok": False, "error": "Впишите выпавший урон."}, 400
                flash(f"«{gs['label']}»: впишите выпавший урон рядом с «Применить».", "error")
                return a.combat_back(cid)
            apply(cid, gid, gs)
            db.commit()
            return a.combat_back(cid)
        for x in gs["rows"]:
            judge(x, gs)
        react(cid, gid, gs)
        store(gid, gs)
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    def fill(gs):
        """Урон, который Мастер бросает сам, — из полей need_N. Не вписан, а кому-то достанется — False."""
        need = gs.pop("need", None)
        if not need:
            return True
        got = [request.form.get(f"need_{i}", type=int) for i in range(len(need))]
        if None in got:
            for r in gs["rows"]:
                judge(r, gs)
            if gs.get("half") or gs.get("keep") or any(not r["ok"] for r in gs["rows"]):
                return False
            return True              # все устояли, урона никому нет
        gs["parts"] = (gs.get("parts") or []) + [{"n": max(0, min(999, n)), "dt": p["dt"]} for n, p in zip(got, need)]
        return True

    def apply(cid, gid, gs):
        """Урон и состояния всем целям сразу по итогам спасбросков; ждущие бросок считаются провалом."""
        db = get_db()
        cast_before = a.cast_look(cid, [r["key"] for r in gs["rows"]] + [gs.get("actor") or ""])          # для «Контрзаклинания» (turntables/counterspell.py)
        snap = a.Snapshot().combat(cid)
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        pub, gm, pieces, drained = [], [], [], 0
        types = "+".join((CR.types_all(gs.get("dtype")) or [])[:2])        # для анимации удара на карточках
        a.boss_src(source(gs)["name"], gs["label"])          # кто пробил порог босса: в итоги боя (turntables/boss_more.py)
        order, src, events = (a.combat_order(cb["id"]) if cb is not None else []), source(gs), []
        turn_cb = order[min(cb["turn"], len(order) - 1)]["id"] if order else None

        def stat(tkey, name, t_st, t_ctx, n, down):
            """Урон по спасброску — в итоги боя, как удар из окна «Действие». У ловушки и погоды существа нет: такой урон
            считается ударом стороны напротив цели (по отряду — «получил отряд»)."""
            ev = a.combat_stat(cid, cb, turn_cb, src["name"], src["key"], tkey, name, t_st, t_ctx, "damage", n, False, down, str(gs.get("dtype") or ""), gs["label"])
            if ev and not src["key"]:
                db.execute("UPDATE combat_events SET actor_side = ? WHERE id = ?", ("party" if a.key_side(tkey) == "enemy" else "enemy", ev))
            events.append(ev)
        for r in gs["rows"]:
            judge(r, gs)
            if r["ok"] is None:
                r["ok"] = False
            parts, why = outcome(r, gs)
            subj = a.subject_by_key(r["key"], cid, snap)
            if not subj:
                continue
            st, ctx, save, is_gm, pub_name, t_cb = subj
            notes = gm if is_gm else pub
            amount, guard = 0, None
            if gs.get("parts"):
                d = a.target_damage(cid, r["key"], [dict(p, dts=[p["dt"]], ru="") for p in parts], gs.get("magical"), extra=r.get("resist") or (), spell=gs.get("spell"))
                amount = with_react(d["total"] if d else sum(p["n"] for p in parts), r)
                if r.get("echo") and amount:
                    amount = SM.echo_before(cid, r["echo"], amount, st, ctx, notes)
                if r.get("taken"):          # урон принимает союзник: «Аура защитника» — как есть, иначе с его защитами
                    t = r["taken"]
                    own = d if t.get("pure") else a.target_damage(cid, t["key"], [dict(p, dts=[p["dt"]], ru="") for p in parts], gs.get("magical"), spell=gs.get("spell"))
                    guard = (t["key"], with_react(own["total"] if own else sum(p["n"] for p in parts), dict(r, taken=None)))
                if d and d["changed"]:
                    gm.append("Расчёт урона — " + d["text"])
                if gs.get("sp") and not guard and getattr(a, "spell_on_save_damage", None):
                    amount = a.spell_on_save_damage(gs, st, ctx, amount, r["ok"])
                if amount:
                    if types:
                        a.tracker.mark_hit(st, "m", types.split("+")[0], types, False, "h" if r["ok"] and gs.get("half") else (d or {}).get("mod", ""))
                    hurt = None
                    if r["kind"] == "pc" or a.reaction_ally(cid, r["key"], source(gs)["key"]):      # не успели ответить или герой не бросал сам — лишнее вернётся
                        hurt = (a.hurt_offers(cid, r["key"], parts, gs.get("magical"), source(gs)) if not r.get("react_asks") else [],
                                (a.tracker.current_hp(st, ctx), int(st.get("temp") or 0)))
                    a.tracker.apply(st, ctx, a._OpForm(op="damage", n=amount), notes)
                    if ctx.is_pc and d:
                        SM.hurt_kinds(st, ctx, d["rows"], notes)
                    if r.get("echo"):
                        who = a.subject_by_key(gs.get("actor") or "", cid, snap) if r["echo"]["do"] == "mirror" and gs.get("actor") != r["key"] else None
                        if SM.echo_after(r["echo"], amount, st, ctx, (who[0], who[1], who[4]) if who else None, notes):
                            who[2]()
                    if hurt:
                        a.hurt_done(cid, r["key"], hurt[0], parts, gs.get("magical"), gs["label"], hurt[1], amount, source(gs), r.get("react_asks") or [])
                    if getattr(a, "subclass_after_save", None):
                        a.subclass_after_save(gs, r["key"], st, ctx, pub_name)     # убитый — в счёт «Мрачной жатвы»
                elif r.get("react_asks"):
                    a.hurt_done(cid, r["key"], [], parts, gs.get("magical"), gs["label"], (0, 0), 0, None, r["react_asks"])
            if not r["ok"] and gs.get("cond") in a.dnd_data.CONDITIONS_BY_ID:
                opt = gs.get("cond_opt") or {}       # срок и повторный спасбросок, если Мастер их задал
                a.tracker.add_condition(st, ctx, gs["cond"], opt.get("rounds"), dict(opt["until"]) if opt.get("until") else None, notes,
                                        dict(opt["save"]) if opt.get("save") else None, None,
                                        opt["conc"] if opt.get("conc") and a.conc_alive(opt["conc"]) else None)
            if not r["ok"] and gs.get("worse") and (row_total(r, gs) is None or row_total(r, gs) <= gs["dc"] - gs["worse"]["by"]):     # провал на 5 и больше
                a.tracker.add_condition(st, ctx, gs["worse"]["cond"], gs["worse"].get("rounds"), None, notes)
            if not r["ok"] and gs.get("exh") and st.get("exhaustion") is not None:     # провал — +уровни истощения
                a.tracker.set_effects(st, ctx, [(c["key"], c.get("rounds")) for c in st["conditions"]],
                                      min(6, st["exhaustion"] + gs["exh"]), notes)
            if not r["ok"] and gs.get("mark") and getattr(a, "subclass_fail_mark", None):
                a.subclass_fail_mark(st, gs["mark"])
                notes.append(f"{pub_name}: метка «{gs['mark'].get('t', '')}».")
            if r["ok"] and gs.get("won"):
                a.subclass_fail_mark(st, gs["won"])
            slay, slain = gs.get("slay") or {}, False
            if slay and not r["ok"] and a.tracker.current_hp(st, ctx) != 0:          # «Защита от смерти» спасает и здесь
                slain = a.tracker.kill(st, ctx, f"{slay['why']} — мгновенная смерть.", notes)
            if slay.get("dread") and r["ok"] and a.tracker.current_hp(st, ctx) != 0:
                a.tracker.add_condition(st, ctx, "frightened", slay["dread"].get("rounds"), slay["dread"].get("until"), notes)
            if gs.get("sp") and getattr(a, "spell_on_save", None):
                a.spell_on_save(gs, cid, r["key"], r["ok"], st, ctx, pub_name, notes, amount)
                if gs.get("ext") and not r["ok"]:          # «Продлённое заклинание»
                    a.metamagic_stretch(st, gs["sp"], (a.dnd_data.SPELLS_BY_ID.get(gs["sp"]) or {}).get("name", ""), gs["actor"])
            if not gs.get("nosave"):
                a.tracker.mark_roll(st, "save", r.get("d"), bool(r["ok"]))
            save()
            if guard and guard[1]:
                g_st, g_ctx, g_save, _, g_name, _ = a.subject_by_key(guard[0], cid, snap)
                a.tracker.apply(g_st, g_ctx, a._OpForm(op="damage", n=guard[1]), pub)
                g_save()
                pub.append(f"{g_name}: {guard[1]} урона вместо союзника ({pub_name})")
                if cb is not None:
                    stat(guard[0], g_name, g_st, g_ctx, guard[1], False)
            down = False
            if t_cb and cb is not None and (amount or slain):
                if a.check_defeat(db, cb, t_cb, st, ctx, amount, {"k": "m", "s": slay["dt"], "t": slay["dt"]} if slain else None):
                    pub.append(f"{pub_name} повержен")
                    down = True
            if cb is not None and (amount or down):
                stat(r["key"], pub_name, st, ctx, amount, down)
            item = db.execute("SELECT * FROM items WHERE id = ?", (slay["item"],)).fetchone() if slain and slay.get("item") else None
            if item:
                pub.append(a.item_spend_charges(item, 1, pub, snap))
            drained += amount if gs.get("leech") else 0
            word = [] if gs.get("nosave") else ["успех" if r["ok"] else "провал"]
            word += [str(amount)] if gs.get("parts") else []
            pieces.append(pub_name + (" — " + ", ".join(word) if word else "")
                          + (" (Легендарное сопротивление)" if r.get("lr_used") else ""))
        subj = a.subject_by_key(gs.get("actor") or "", cid, snap) if drained > 1 else None
        if subj:
            a.tracker.apply(subj[0], subj[1], a._OpForm(op="heal", n=drained // 2), gm if subj[3] else pub)
            subj[2]()
        if gs.get("sp") and getattr(a, "spell_saves_done", None):
            a.spell_saves_done(gs, cid, snap, pub, gm)      # после всех целей: лечение заклинателя за вампиризм
        if getattr(a, "subclass_saves_done", None):
            a.subclass_saves_done(gs, cid, snap, pub, gm)   # «Мрачная жатва»: заклинатель лечится за убитых
        db.execute("UPDATE group_saves SET status = 'applied', data = ? WHERE id = ?", (json.dumps(gs, ensure_ascii=False), gid))
        if gs.get("area"):
            a.vtt_area_done(cid, gs["area"])
        a.pass_turn_if_defeated(cid, snap, pub, gm)
        hid = a.hidden_combatants(cid)
        unseen = [r["name"] for r in gs["rows"] if a.veiled(cid, r["key"], hid)] if hid else []
        if unseen:          # в общей строке они — «Кто-то»
            gm.insert(0, a.veil_note(unseen))
        line = gs["label"] + (": " if gs.get("nosave") else f" — спасбросок {AB_SHORT[gs['ab']]} Сл {gs['dc']}: ") + "; ".join(pieces) + \
            (" урона" + (f" ({gs['dtype']})" if gs.get("dtype") else "") if gs.get("parts") else "")
        log_id = a.log_event(cid, [line] + pub, kind="action", undo=snap.dump())
        for ev in filter(None, events):          # отмена этой записи убирает её урон из итогов боя и статистики
            db.execute("UPDATE combat_events SET log_id = ? WHERE id = ?", (log_id, ev))
        a.cast_absorb(cid, gid, cast_before, log_id)
        if gm:
            a.log_event(cid, gm, kind="info", gm_only=True)
