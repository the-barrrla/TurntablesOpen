"""Скорость на время: заклинания, зелья и вещи, которые включают в окне «Действие».

«Полёт», «Паук», «Скороход», «Зелье полёта», «Крылья полёта»: после действия на существо ложится метка со знаками go
(turntables/speeds.py) и сроком — «Мой ход», поле и лист считают по ней скорость, пока метка жива. Кончилась концентрация или
срок — метки нет, и скорость прежняя. «Ускорение» и «Замедление» живут в эффектах КД (turntables/ac_effects.py).
Надетые вещи («Кольцо плавания») — speeds.ITEMS: они действуют без действия.

Подключение: install(app_module) — после spell_effects.py и clock_effects.py.
"""
import json

from turntables import ac_effects
from turntables import dnd_data as D
from turntables import marks as M
from turntables import speeds as S

SOLID = "bludg+pierce+slash"                 # газ, облако, вода: сопротивление немагическому оружию
CLOUD = {"go": "only:fly fly:10h", "dt": SOLID, "nm": 1, "rf": "adv:sv:str,dex,con", "note": "проходит в щели; не говорит, не атакует и не колдует"}

# Заклинания. go — знаки скоростей; mins — срок в минутах; to: "me" — на заклинателя, "t" — на отмеченные цели (никого — на себя);
# opts — варианты [(id, подпись, поля)]; up — что прибавить за круг выше своего; until "turn" — до конца этого хода;
# fail — метка у тех, кто провалил спасбросок; dt, nm, rf, note — как у меток.
SPELLS = {
    "fly": {"go": "fly:60", "mins": 10, "to": "t", "note": "заклинание кончится в воздухе — цель упадёт"},
    "spider-climb": {"go": "climb:w", "mins": 60, "to": "t", "note": "по стенам и потолкам, руки свободны"},
    "longstrider": {"go": "all:+10", "mins": 60, "to": "t"},
    "gaseous-form": dict(CLOUD, mins=60, to="t"),
    "wind-walk": {"go": "fly:300", "mins": 480, "to": "t", "dt": SOLID, "nm": 1,
                  "note": "в облике облака — только Рывок или вернуть себе прежний вид: на это уходит минута"},
    "freedom-of-movement": {"go": "all:easy swim:free", "mins": 60, "to": "t",
                            "note": "магия не замедляет, не парализует и не опутывает; 5 фт. движения — выбраться из оков и захвата"},
    "alter-self": {"mins": 60, "to": "me", "opts": [
        ("swim", "Приспособиться к воде", {"go": "swim:w", "note": "дышите под водой"}),
        ("look", "Сменить внешность", {}),
        ("claw", "Отрастить оружие", {"note": "когти, клыки или рога: 1к6 и +1 к атаке и урону, магические"})]},
    "investiture-of-wind": {"go": "fly:60", "mins": 10, "to": "me", "note": "дальнобойные атаки оружием по вам — с помехой; действием — ураган в кубе 15 фт."},
    "draconic-transformation": {"go": "fly:60", "mins": 1, "to": "me", "effect": "damage", "note": "слепое зрение 30 фт.; бонусным действием — дыхание"},
    "tashas-otherworldly-guise": {"go": "fly:40", "mins": 1, "to": "me", "ac": 2, "opts": [
        ("low", "Нижние планы", {"dt": "fire+poison", "imm": 1, "ci": "poisoned"}),
        ("high", "Верхние планы", {"dt": "radiant+necrotic", "imm": 1, "ci": "charmed"})]},
    "ashardalons-stride": {"go": "walk:+20", "up": 5, "mins": 1, "to": "me", "note": "без провоцированных атак; кто в 5 фт. от пути — 1к6 огнём, раз за ход"},
    "guardian-of-nature": {"mins": 1, "to": "me", "opts": [
        ("beast", "Первобытный зверь", {"go": "walk:+10", "note": "атаки от Силы — с преимуществом, рукопашные — ещё 1к6 силовым полем; тёмное зрение 120 фт."}),
        ("tree", "Великое древо", {"rf": "adv:sv:con", "temp": 10, "note": "атаки от Ловкости и Мудрости — с преимуществом; земля в 15 фт. труднопроходима для врагов"})]},
    "zephyr-strike": {"go": "walk:+30", "until": "turn", "to": "me", "note": "после атаки с преимуществом; провоцированных атак нет, пока держится заклинание"},
    "earthbind": {"go": "fly:0", "mins": 1, "to": "t", "fail": True, "note": "летящий опускается на 60 фт. за ход"},
    "ray-of-frost": {"spd": -10, "until": "start", "to": "t", "hurt": True, "effect": "damage"},
}
# Вещи: ключ — mid (магические предметы) или srd (снаряжение). ask — у вещи есть и другие применения: спросить отметкой; off — повторное
# применение выключает; econ — чем тратится ход, если у самой вещи этого нет.
ITEMS = {
    "potion-flying": {"go": "fly:wh", "mins": 60},
    "potion-climbing": {"go": "climb:w", "mins": 60, "note": "лезть — Атлетика с преимуществом"},
    "potion-gaseous-form": dict(CLOUD, mins=60),
    "potion-speed": {"haste": 10},
    "potion-of-aqueous-form": {"go": "only:swim swim:30", "mins": 10, "dt": SOLID, "nm": 1, "rf": "adv:sv:str,dex,con", "note": "не говорит, не атакует и не колдует"},
    "oil-of-slipperiness": dict(SPELLS["freedom-of-movement"], mins=480),
    "wings-of-flying": {"go": "fly:60", "mins": 60, "off": True, "econ": "action", "note": "потом крылья не появятся 1к12 часов"},
    "boots-of-speed": {"go": "walk:x2", "mins": 10, "off": True, "econ": "bonus", "note": "провоцированные атаки по вам — с помехой; всего 10 минут до долгого отдыха"},
    "shrieking-greaves": {"go": "walk:+30", "mins": 1, "rf": "adv:sv:dex"},
    "crown-of-whirling-comets": {"go": "fly:wh", "mins": 10, "ask": True, "econ": "bonus"},
    "amethyst-lodestone": {"go": "fly:wh", "mins": 10, "ask": True, "econ": "bonus"},
    "nimbus-coronet": {"go": "fly:60", "mins": 1, "ask": True, "dt": SOLID, "econ": "action"},
    "wheel-of-stars": {"go": "fly:60", "mins": 10, "ask": True, "econ": "action", "note": "«полёт», держится на концентрации"},
}


def lasts(e):
    n = e.get("mins")
    return {"turn": "до конца этого хода", "start": "до начала вашего следующего хода"}.get(e.get("until")) or \
        ("на минуту" if n == 1 else f"на {n} минут" if n and n < 60 else "на час" if n == 60 else f"на {n // 60} часов" if n else "")


def what(e):
    """Что получит цель: «полёт 60 фт.»; у «Луча холода» — «скорость −10 фт.»; без скорости — пусто."""
    return "«Ускорение»: скорость вдвое больше, +2 к КД" if e.get("haste") else S.words(e.get("go")) or (f"скорость −{-e['spd']} фт." if e.get("spd") else "")


def term(main, e):
    """«полёт 60 фт. на час», но «полёт — как ходьба, парите, на час»."""
    return f"{main}{',' if main.endswith('парите') else ''} {lasts(e)}"


def said(e):
    """Строка «Сайт сделает сам» для окна действия."""
    if e.get("haste"):
        return f"{what(e)}, на минуту."
    who = "" if e["to"] == "me" else "тем, кто провалил спасбросок, — " if e.get("fail") else "при попадании — " if e.get("hurt") else ""
    bits = [f"{n}: {what(x)}" for _k, n, x in e.get("opts") or [] if what(x)]
    main = what(e)
    if bits:
        main = "; ".join(([main] if main else []) + bits)
    text = who + term(main, e)
    return text[:1].upper() + text[1:] + ("; повторное применение выключает." if e.get("off") else ", пока держится концентрация." if e.get("conc") else ".")


for _k, _e in SPELLS.items():
    _e["conc"] = bool((D.SPELLS_BY_ID.get(_k) or {}).get("concentration")) and _e.get("until") != "turn"
for _e in ITEMS.values():
    _e.setdefault("to", "me")
HINTS = {k: (e.get("effect", "none"), said(e)[:1].lower() + said(e)[1:]) for k, e in SPELLS.items()}
CHOICES = {k: [[o[0], o[1] + (f": {what(o[2])}" if what(o[2]) else "")] for o in e["opts"]] for k, e in SPELLS.items() if e.get("opts")}


def item_key(data):
    d = data or {}
    return next((k for k in ((d.get("mid") or "").split(":")[0], d.get("srd") or "") if k in ITEMS), "")


def item_use(data):
    """Для окна действия: {"text", "ask", "econ"} — или None, когда вещь скорости не даёт."""
    k = item_key(data)
    if not k or (data or {}).get("unid"):
        return None
    e = ITEMS[k]
    return {"text": said(e), "ask": term(what(e)[:1].upper() + what(e)[1:], e) if e.get("ask") else "", "econ": e.get("econ", "")}


def spec(e, opt="", over=0):
    """Поля метки с учётом варианта и круга ячейки."""
    out = {k: v for k, v in e.items() if k != "opts"}
    pick = next((x for x in e.get("opts") or [] if x[0] == opt), None) or (e["opts"][0] if e.get("opts") else None)
    if pick:
        out.update(pick[2], title=pick[1])
    if out.get("up") and over > 0:
        kind, _, n = out["go"].partition(":+")
        out["go"] = f"{kind}:+{int(n) + out['up'] * over}"
    return out


def fail_mark(sp, akey, a_name):
    """Метка для тех, кто провалит спасбросок группы («Узы земли»): {k, t, …} или None."""
    e = SPELLS.get(sp)
    if not e or not e.get("fail"):
        return None
    name = D.SPELLS_BY_ID[sp]["name"]
    return {"k": "spell", "t": name, "sp": sp, "src": akey, "src_name": a_name, "go": e["go"], "note": e.get("note"), "rounds": e["mins"] * 10,
            **({"conc": {"src": akey, "spell": name}} if e["conc"] else {})}


def install(a):
    def put(e, name, sp, kind, akey, a_name, a_cb, wt, st, pub, notes, old=None):
        """Метка на одном существе. Повтор того же — заново со своим сроком, а не вдвое; old — сменили только вариант («Смена обличья»)
        под прежней концентрацией: срок остаётся."""
        st["marks"] = [m for m in st.get("marks") or [] if not (m["k"] == kind and m.get("sp") == sp)]
        kw = {k: e[k] for k in ("go", "spd", "rf", "dt", "nm", "imm", "ci", "note") if e.get(k)}
        if e.get("until"):
            kw.update({"until": {"who": f"cb:{a_cb}", "when": "end" if e["until"] == "turn" else "start", "skip": 0}} if a_cb else {"rounds": 1})
        else:
            kw.update(rounds=e["mins"] * 10, mins=e["mins"], ends=wt + e["mins"] if wt is not None else None)
        kw.update({k: old[k] for k in ("rounds", "mins", "ends") if old and k in old})
        if e.get("conc"):
            kw["conc"] = {"src": akey, "spell": name}
        M.add(st, kind, name + (f": {e['title'].lower()}" if e.get("title") else ""), sp=sp, src=akey, src_name=a_name, same=False,
              **{k: v for k, v in kw.items() if v is not None})
        if e.get("ac"):
            ac_effects.add(st, "custom", value=e["ac"], label=name, rounds=e["mins"] * 10, source=akey)
        left = M.left_text(kw.get("rounds"), kw.get("mins")) if not e.get("until") else ""
        notes.append(f"{pub}: «{name}» — " + ", ".join(x for x in (f"ещё {left}" if left else lasts(e), what(e)) if x).rstrip(".") + ".")

    def world_time(cid):
        return a.get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]

    def spell_speed(cid, sp, f, level, actor_key, actor, target_keys, names, snap, notes):
        """После заклинания: метка со скоростью на заклинателе или на целях."""
        e = SPELLS.get(sp)
        if not e or e.get("hurt"):
            return
        name, base = D.SPELLS_BY_ID[sp]["name"], D.SPELLS_BY_ID[sp]["level"]
        a_st = actor[0]
        old = next((m for m in a_st.get("marks") or [] if m["k"] == "spell" and m.get("sp") == sp and (m.get("conc") or {}).get("src") == actor_key), None)
        again = e["to"] == "me" and old and not f.get("slot")          # повтор под своей концентрацией: дыхание дракона, ураган
        if again and not e.get("opts"):
            return
        got = spec(e, f.get("go_opt", ""), (level or 0) - base)
        keys = [actor_key] if e["to"] == "me" else [k for k in dict.fromkeys(target_keys) if k in names] or ([] if e.get("fail") else [actor_key])
        wt = world_time(cid)
        for key in keys:
            subj = actor if key == actor_key else a.subject_by_key(key, cid, snap)
            if not subj:
                continue
            st, ctx, save, _gm, pub, _cb = subj
            put(got, name, sp, "spell", actor_key, actor[4], actor[5], wt, st, pub, notes, old if again else None)
            if got.get("temp") and not again:
                a.tracker.apply(st, ctx, a._OpForm(op="temp", n=got["temp"]), notes)
            save()

    def item_speed(cid, f, ch, actor_key, actor, target_keys, names, snap, notes):
        """После предмета: зелье, крылья, сапоги. Выпил или включил — тот, кого отметили целью, иначе сам."""
        src = f.get("src_sel", "")
        iid = src[9:] if src.startswith("src-item=") else f.get("use_item") or ""
        row = a.get_db().execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?", (int(iid), ch["id"])).fetchone() if str(iid).isdigit() else None
        if row is None and str(iid).isdigit():          # последнее зелье ушло из сумки до этого шага
            row = snap_row(snap, int(iid))
        d = json.loads(row["data"] or "{}") if row else {}
        k = item_key(d)
        if not k or d.get("unid") or ITEMS[k].get("ask") and f.get("item_go") != "1":
            return
        e, sp = ITEMS[k], f"item:{k}"
        wt = world_time(cid)
        mine = e.get("off") or e.get("ask")                  # крылья и сапоги — на хозяине; зелье можно влить и другому
        for key in [x for x in dict.fromkeys([] if mine else target_keys) if x in names] or [actor_key]:
            subj = actor if key == actor_key else a.subject_by_key(key, cid, snap)
            if not subj:
                continue
            st, _ctx, save, _gm, pub, _cb = subj
            old = [m for m in st.get("marks") or [] if m["k"] == "other" and m.get("sp") == sp]
            if e.get("haste"):
                ac_effects.add(st, "haste", rounds=e["haste"])
                notes.append(f"{pub}: {what(e)}, на минуту.")
            elif old and e.get("off"):
                st["marks"] = [m for m in st["marks"] if m not in old]
                notes.append(f"{pub}: «{row['name']}» — выключено.")
            else:
                put(e, row["name"], sp, "other", actor_key, actor[4], actor[5], wt, st, pub, notes)
            save()

    def snap_row(snap, iid):
        """Строка вещи из снимка отмены: сама она уже удалена."""
        return next((x["v"] for x in snap.items if x["k"] == f"item:{iid}" and isinstance(x["v"], dict)), None)

    def hand_speed(cid, key, kind, ft, mins):
        """Скорость, о которой сайт не знает (эликсир, решение Мастера): вид, футы и срок называет сам игрок. mins 0 — до конца хода.
        → (заметки, только Мастеру, снимок) или None — такого существа нет."""
        snap, notes = a.Snapshot(), []
        subj = a.subject_by_key(key, cid, snap)
        if not subj:
            return None
        st, _ctx, save, gm, pub, cb = subj
        name = f"{S.NAMES[kind]} {'+' if kind == 'walk' else ''}{ft} фт."
        go = f"walk:+{ft}" if kind == "walk" else f"{kind}:{ft}"
        put({"go": go, **({"mins": mins} if mins else {"until": "turn"})}, name, f"hand:{kind}", "other", key, pub, cb, world_time(cid), st, pub, [])
        notes.append(f"{pub}: {name[:1].lower()}{name[1:].rstrip('.')}., {'до конца этого хода' if not mins else lasts({'mins': mins})}.")
        save()
        return notes, gm, snap

    def hand_drop(cid, key, sp):
        snap = a.Snapshot()
        subj = a.subject_by_key(key, cid, snap)
        old = [m for m in subj[0].get("marks") or [] if m.get("sp") == sp and sp.startswith("hand:")] if subj else []
        if not old:
            return None
        subj[0]["marks"] = [m for m in subj[0]["marks"] if m not in old]
        subj[2]()
        return [f"{subj[4]}: «{old[0]['t'].rstrip('.')}» — больше не действует."], subj[3], snap

    prev_after = a.spell_after

    def spell_after(c, tkey, st, ctx, pub, effect, amount, half, notes):
        """После урона цели: «Луч холода» замедляет того, кого ранил."""
        prev_after(c, tkey, st, ctx, pub, effect, amount, half, notes)
        e = SPELLS.get((c or {}).get("sp") or "")
        if e and e.get("hurt") and effect == "damage" and amount:
            put(e, c["name"], c["sp"], "spell", c["actor"], c["a_pub"], c["a_cb"], c["wt"], st, pub, notes)

    a.hand_speed, a.hand_drop = hand_speed, hand_drop
    a.spell_speed, a.item_speed, a.spell_after = spell_speed, item_speed, spell_after
