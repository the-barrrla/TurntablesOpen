"""Архетипы homebrew в настоящем бою: каждая кнопка окна «Действие» каждого архетипа на каждом уровне, где у него есть умение.
Форма собирается так же, как её собирает окно (data-mech пункта списка → static/action-form.js), и уходит в тот же обработчик;
после записи сверяется всё, что окно обещало: счётчик, урон, лечение, временные хиты, метка, состояние, срок, спасбросок.
Зовут tests/test_homebrew_fight_*.py."""
import html as H
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import combat_rules as CR, bestiary
from turntables import book_rules as B
from turntables import dnd_data as D
from turntables import homebrew_archetypes as HA
from turntables import marks as M
from turntables import subclass_mech as SM
from turntables import subclasses_data as S

AB = {"str": 16, "dex": 16, "con": 16, "int": 16, "wis": 16, "cha": 16}
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T, E = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
BASE = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"])
x("UPDATE campaigns SET books_off = ? WHERE id = ?", (json.dumps({"hb": sorted(HA.BOOK_NAMES), "v": B.VERSION}), cid))


def item(name, **data):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 2, ?, 0, ?)",
             (T, name, json.dumps(dict({"equipped": True, "proficient": True}, **data), ensure_ascii=False), A.now()))


BOW = item("Короткий лук", srd="shortbow", damage="1к6", dtype="колющий", props=["ammo", "twohand"], range="80/320", ranged=True)
SWORD = item("Рапира", srd="rapier", damage="1к8", dtype="колющий", props=["finesse"])
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [T, E], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["ref_id"] == T and r["kind"] == "pc" else str(10 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
OGRE = next(r["id"] for r in rows if r["kind"] == "enemy")
ME = next(r["id"] for r in rows if r["kind"] == "pc" and r["ref_id"] == T)
MKEY, OKEY, EKEY = f"pc:{T}", f"en:{OGRE}", f"pc:{E}"

st = lambda ch=T: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"] or "{}")      # noqa: E731
foe = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (OGRE,))[0]["state"] or "{}")      # noqa: E731
log = lambda n=5: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
bad, done = [], {"act": 0, "stance": 0, "save": 0, "hit": 0, "react": 0, "trig": 0}


def note(who, text):
    bad.append(f"{who}: {text}")
    print("  ✗", bad[-1])


def data_of(cls, sub, lvl, choices=None):
    return dict(BASE, **{"class": cls, "subclass": sub, "level": lvl, "feats": [], "choices": choices or {}, "abilities_base": AB, "race": "human", "subrace": ""}, **({"spell_ids": ["fire-bolt"], "prepared_ids": ["fire-bolt"]} if cls in ("wizard", "sorcerer") else {}))


def hero(cls, sub, lvl, choices=None):
    d = data_of(cls, sub, lvl, choices)
    x("DELETE FROM combatants WHERE name = 'Призванный'")          # спутник прошлого героя: его ход сбил бы очередь
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    fresh()
    return d


HD = 20                                   # Костей Хитов у проверяемого героя: сверяется только разница
FORM = {"kind": "wild", "ref": "srd:brown-bear", "name": "Бурый медведь", "hp": 34, "hp_max": 34, "ac": 11, "speed": "40 фт.", "pts": 9}


PILE = []                                 # счётчики-копилки (после отдыха пусты): перед кнопкой наполняем


def fresh(rage=False, form=None):
    """Все запасы полные, меток нет; у Торина и Элары по 5 хитов, у огра — 500, ход Торина."""
    with A.app.test_request_context():
        for ch in (T, E):
            s = A.tracker.normalize({})
            s.update(hp=5, resources=[dict(r) for r in PILE] if ch == T else [], toggles={"rage": True} if rage and ch == T else {}, form=dict(form) if form and ch == T else None)
            A.save_char_state(ch, s)
        A.get_db().commit()
    x("UPDATE combatants SET econ='{}'")
    x("UPDATE combatants SET hp=500, hp_max=500, state='{}', defeated='' WHERE id=?", (OGRE,))
    x("UPDATE combats SET turn=0, events='[]'")
    x("DELETE FROM group_saves")
    x("DELETE FROM reaction_asks")


def window():
    """Что показывает окно «Действие»: {умение: {econ, mech: [...]}}."""
    page = pl.get(f"/campaign/{cid}/action?actor={MKEY}").get_data(as_text=True)
    box = re.search(r'<select id="src-feature".*?</select>', page, re.S)
    out = {}
    for m in re.finditer(r'<option value="([^"]+)"([^>]*)>', box.group(0) if box else ""):
        mech = re.search(r"data-mech='([^']*)'", m.group(2))
        econ = re.search(r'data-econ="([^"]*)"', m.group(2))
        out[H.unescape(m.group(1))] = {"econ": econ.group(1) if econ else "", "mech": json.loads(H.unescape(mech.group(1))) if mech else []}
    dc = re.search(r'id="gs_dc"[^>]*value="(\d*)"', page) or re.search(r'value="(\d*)"[^>]*id="gs_dc"', page)
    return out, int(dc.group(1)) if dc and dc.group(1) else 0


def attacks():
    """Чем герой может ударить: то же, что в окне атаки."""
    with A.app.test_request_context():
        return A.attack_sources(MKEY, cid)


def form_of(name, econ, m, opt, dc0, target, amount):
    """Поля формы — как их заполняет окно (featMech и mechPreset в static/action-form.js)."""
    f = {"csrf_token": pl.t, "actor": MKEY, "type": "feature", "src_sel": f"src-feature={name}", "desc": name, "econ": m["econ"] or econ or "action", "effect": "none",
         "mech_key": m["key"], "override": "1"}
    if opt:
        f["mech_opt"] = opt[0]
    if m.get("temp_dice"):
        f["mech_temp"] = "7"
    if m.get("roll"):
        f["mech_roll"] = "1"
    if m["kind"] != "act":
        return f
    f.update(effect=m["effect"] or "none", dtype=m["dt"], target=target)
    if m["table"] or m.get("roll"):
        f["mech_roll"] = "1"
    if m["n_max"]:
        f["mech_n"] = "1"
    if f["effect"] != "none":
        f["amount"] = str(amount)
    if m["save"]:
        f.update(gs_on="1", gs_ab=m["save"], gs_dc=str(m["dc"] or dc0), gs_half="1" if m["half"] else "")
    if m["cond"]:
        until = m["until"] or "rounds"
        f.update(cond=m["cond"], cond_dur=until, cond_rounds=str(m["rounds"] or "") if until == "rounds" else "")
        if m["resave"]:
            f.update(cond_save_ab=m["save"], cond_save_dc=str(m["dc"] or dc0), cond_save_when="hurt" if m["resave"] == "hurt" else "end")
    return f


def left(s, key, full):
    if key == "hd":                       # Кости Хитов — не счётчик: потраченные лежат отдельно
        return full - (s.get("hd_used") or 0)
    r = next((r for r in s["resources"] if r.get("key") == key), None)
    return r["cur"] if r else full


def press(who, name, econ, m, opt, dc0, calc, presets):
    """Нажать одну кнопку и сверить всё обещанное."""
    spec = next(s for s in SM.specs(calc) if s["key"] == m["key"])
    ours = (m["effect"] in ("heal", "temp")) if m["kind"] == "act" else True
    target, amount = (EKEY if ours else OKEY), 6
    fresh(rage=spec.get("need") == "rage", form=FORM if spec.get("pts") or spec.get("gain") == "pts" or spec.get("end") == "wild" else None)
    if str(spec.get("need") or "").startswith("mark:"):          # работает, пока держится своё умение
        put_state(marks=[{"id": "t1", "k": "other", "t": "облик", "sp": spec["need"][5:], "src": MKEY}])
    if spec.get("on_mark"):
        x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"marks": [{"id": "t2", "k": "other", "t": "метка", "sp": spec["on_mark"], "src": MKEY}]}), OGRE))
    if spec.get("daily"):          # «Знамение»: числа вписаны после отдыха — окно отдыха заводит и счётчик
        p = next(p for p in presets if p[0] == spec["res"])
        put_state(daily={spec["daily"]: [[18, 0]] * p[2]}, resources=[{"key": p[0], "name": p[1], "max": p[2], "cur": p[2], "reset": p[3]}])
        opt, spec = ("0", "18"), dict(spec, tmark=dict(spec["tmark"], sp=spec["key"] + "0"))
    f = form_of(name, econ, m, opt, dc0, target, amount)
    r = pl.post(f"/campaign/{cid}/action", data=f)
    if r.status_code != 302 or "/action" in r.headers["Location"]:
        page = pl.get(r.headers["Location"]).get_data(as_text=True) if r.status_code == 302 else ""
        why = re.findall(r'class="flash[^"]*"[^>]*>(.*?)</', page, re.S)
        return note(who, f"не записалось ({r.status_code}): {[re.sub('<[^>]+>', '', w).strip() for w in why][:2]}")
    s, o, e, full = st(), foe(), st(E), dict({p[0]: p[2] for p in presets}, hd=HD)
    tail = log(3)
    if spec.get("res"):
        n = int(opt[0]) if spec.get("n") == "opt" else 1 if m.get("n_max") else spec.get("n", 1)
        if spec["res"] not in full:
            note(who, f"счётчика {spec['res']} у героя нет")
        elif left(s, spec["res"], full[spec["res"]]) != full[spec["res"]] - n:
            note(who, f"счётчик {spec['res']}: было {full[spec['res']]}, тратится {n}, осталось {left(s, spec['res'], full[spec['res']])}")
    if m["kind"] == "stance":
        done["stance"] += 1
        return check_stance(who, spec, opt, s, tail)
    done["act"] += 1
    check_act(who, spec, m, f, s, o, e, amount, target, tail)


def check_with(who, spec, presets):
    """Облик без кнопки: включается сам вместе с яростью, «Диким обликом» или «Безрассудной атакой» — так, как это делает герой."""
    what, full = spec["with_"], dict({p[0]: p[2] for p in presets}, hd=HD)
    if what == "slay":          # ставит триггер «добил врага» — его проверяет check_trigger
        return
    fresh(rage=what == "reckless" and spec.get("need") == "rage")
    if spec.get("cure"):
        put_state(conditions=[{"key": k, "rounds": None} for k in spec["cure"].split(",")])
    if what == "rage":
        r = pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": MKEY, "key": "rage", "on": "1"})
    elif what.startswith("spend:"):          # облик включает сама трата счётчика
        with A.app.test_request_context():
            s, ch = A.load_char_state(T), A.get_character(T)
            A.spend_resource(s, A.char_ctx(ch), what[6:], 1)
            A.save_char_state(T, s)
            A.get_db().commit()
        r = gm.get("/live")
    elif what == "reckless":
        r = pl.post(f"/campaign/{cid}/toggle", data={"csrf_token": pl.t, "actor": MKEY, "key": "reckless", "on": "1"})
        r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": MKEY, "target": OKEY, "src": f"src-weapon={SWORD}", "d1": "15", "d2": "15"})
    else:
        r = pl.post(f"/character/{T}/shape", data={"csrf_token": pl.t, "mode": "wild", "ref": "srd:wolf", "econ": "action"})
    s = st()
    done["stance"] += 1
    if r.status_code >= 400:
        return note(who, f"{what}: {r.status_code} {r.get_data(as_text=True)[:120]}")
    check_stance(who, spec, None, s, log(4))
    if [c for c in s.get("conditions") or [] if c["key"] in (spec.get("cure") or "").split(",")]:
        note(who, f"состояния не сняты: {s['conditions']}")
    if spec.get("res") and left(s, spec["res"], full.get(spec["res"])) != full.get(spec["res"], 0) - spec.get("n", 1):
        note(who, f"счётчик {spec['res']} не потрачен")


def check_stance(who, spec, opt, s, tail):
    mine = [k for k in s.get("marks") or [] if k.get("sp") == spec["key"]]
    head = next((k for k in mine if k["k"] == "other"), None)
    if not head:
        return note(who, f"метки облика нет: {s.get('marks')} {tail}")
    if spec.get("rounds") == "roll":          # столько минут, сколько выпало: в проверке всегда 1
        spec = dict(spec, rounds=10)
    if spec.get("rounds") and head.get("rounds") != spec["rounds"] and (head.get("left") or head.get("n")) != spec["rounds"]:
        note(who, f"срок метки {head} вместо {spec['rounds']}")
    if spec.get("until") and (head.get("until") or {}).get("when") != {"turn": "end"}.get(spec["until"], spec["until"]):
        note(who, f"метка не «до {spec['until']}»: {head}")
    if spec.get("resist") and not any(k["k"] == "resist" and k.get("dt") == (opt[0] if spec["resist"] == "opt" else spec["resist"]) for k in mine):
        note(who, f"сопротивления {spec['resist']} нет")
    if spec.get("ac") and not any(e_.get("value") == int(spec["ac"][opt[0]] if isinstance(spec["ac"], dict) else spec["ac"]) and e_.get("label") == spec["name"] for e_ in s.get("ac_effects") or []):
        note(who, f"прибавки к КД {spec['ac']} нет: {s.get('ac_effects')}")
    if spec.get("temp") and s.get("temp") != (s.get("temp") if spec["temp"] == "max" and s.get("temp", 0) > 9 else int(spec["temp"])):
        note(who, f"временные хиты {s.get('temp')} вместо {spec['temp']}")
    if spec.get("temp_dice") and s.get("temp") != 7:
        note(who, "вписанные временные хиты не легли")
    if spec.get("cond") and not any(c.get("key") == spec["cond"] for c in s.get("conditions") or []):
        note(who, f"состояния {spec['cond']} нет: {s.get('conditions')}")
    if spec.get("conc") and (s.get("conc") or {}).get("spell") != spec["name"]:
        note(who, f"концентрации нет: {s.get('conc')}")
    if spec.get("spd") and speed_with(s) == speed_with(dict(s, marks=[])):
        note(who, f"скорость не изменилась: {head.get('spd')}")
    for k in ("rf", "spd"):
        if spec.get(k) and str(head.get(k)) != str(spec[k]):
            note(who, f"{k}: {head.get(k)} вместо {spec[k]}")


def check_tmark(who, tm, spec, state):
    """Метка заготовки на цели: своя, со сроком и с тем, что обещано (скорость, ▲/▼, прибавки)."""
    k = next((k for k in state.get("marks") or [] if k.get("src") == MKEY and k.get("sp") == (tm.get("sp") or spec["key"])), None)
    if not k or tm.get("sp") and not isinstance(tm["sp"], str):
        return note(who, f"метки на цели нет: {state.get('marks')}")
    if tm.get("spd") and speed_with(state) == 30:
        note(who, f"скорость цели не изменилась: {k.get('spd')}")
    if tm.get("rounds") and k.get("rounds") != tm["rounds"]:
        note(who, f"срок метки {k.get('rounds')} вместо {tm['rounds']}")
    for f in ("rf", "die", "neg", "scope", "uses", "add"):
        if f == "rf" and set(str(tm.get(f) or "").split()) <= set(str(k.get(f) or "").split()):      # к обещанному прибавлены hit, hurt и прочее
            continue
        if tm.get(f) and str(k.get(f)) != str(tm[f]) and not (tm[f] is True and k.get(f)):
            note(who, f"{f} метки: {k.get(f)} вместо {tm[f]}")


def speed_with(s, base=30):
    return M.apply_speed(base, s.get("marks"))


def check_act(who, spec, m, f, s, o, e, amount, target, tail):
    eff = m["effect"]
    hurt = 500 - q("SELECT hp FROM combatants WHERE id=?", (OGRE,))[0]["hp"]
    if eff == "damage" and not m["save"] and hurt != amount:
        note(who, f"урон {hurt} вместо {amount} ({m['dt']}): {tail}")
    if eff == "heal" and e["hp"] != 5 + amount:
        note(who, f"лечение: {e['hp']} вместо {5 + amount}: {tail}")
    if eff == "temp" and e["temp"] != amount:
        note(who, f"временные хиты: {e['temp']} вместо {amount}")
    who_st = {OKEY: o, EKEY: e}[target]
    tm = spec.get("tmark")
    if not m["save"]:
        if m["cond"] and not any(c.get("key") == m["cond"] for c in who_st.get("conditions") or []):
            note(who, f"состояния {m['cond']} на цели нет: {who_st.get('conditions')}")
        if tm:
            check_tmark(who, tm, spec, who_st)
        return
    if eff in ("heal", "temp"):
        return
    done["save"] += 1
    row = (q("SELECT * FROM group_saves ORDER BY id DESC") or [None])[0]
    if not row:
        return note(who, f"просьбы о спасброске нет: {tail}")
    gs = json.loads(row["data"])
    if gs["ab"] != m["save"] or gs["dc"] != int(f["gs_dc"]) or not m["dc"] and gs["dc"] < 8:
        note(who, f"спасбросок {gs['ab']} Сл {gs['dc']} вместо {m['save']} {f['gs_dc']}")
    gm.post(f"/gsave/{row['id']}/gm", data={"csrf_token": gm.t, "action": "fail", "row": OKEY})
    gm.post(f"/gsave/{row['id']}/gm", data={"csrf_token": gm.t, "action": "apply"})
    o, hurt = foe(), 500 - q("SELECT hp FROM combatants WHERE id=?", (OGRE,))[0]["hp"]
    if eff == "damage" and hurt != amount:
        note(who, f"провал: урон {hurt} вместо {amount} ({m['dt']})")
    if m["cond"]:
        c = next((c for c in o.get("conditions") or [] if c.get("key") == m["cond"]), None)
        if not c:
            note(who, f"провал: состояния {m['cond']} нет: {o.get('conditions')}")
        elif m["resave"] and not c.get("save"):
            note(who, f"повторного спасброска нет: {c}")
        elif m["until"] and not c.get("until") or m["rounds"] and not m["until"] and c.get("rounds") != m["rounds"]:
            note(who, f"срок состояния: {c} вместо {m['rounds'] or m['until']}")
    if tm:
        check_tmark(who + ", провал", tm, spec, o)
    # тот же бросок с успехом: половина или ничего
    if eff == "damage":
        fresh(rage=spec.get("need") == "rage", form=FORM if spec.get("pts") or spec.get("gain") == "pts" or spec.get("end") == "wild" else None)
        if str(spec.get("need") or "").startswith("mark:"):
            put_state(marks=[{"id": "t1", "k": "other", "t": "облик", "sp": spec["need"][5:], "src": MKEY}])
        pl.post(f"/campaign/{cid}/action", data=f)
        gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
        gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "ok", "row": OKEY})
        gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
        hurt = 500 - q("SELECT hp FROM combatants WHERE id=?", (OGRE,))[0]["hp"]
        if hurt != (amount // 2 if m["half"] else 0):
            note(who, f"успех: урон {hurt}, половина={m['half']}")


# ------------------------------------------------------------------ добавки «После попадания»
def put_state(ch=T, **kw):
    with A.app.test_request_context():
        s = A.load_char_state(ch)
        s.update(kw)
        A.save_char_state(ch, s)
        A.get_db().commit()


def ready(h, calc):
    """Выполнить условие добавки: ярость, свой облик, метка на цели. → можно ли."""
    if " " in (h.get("need") or ""):          # несколько условий сразу
        return next((w for w in (ready(dict(h, need=n), calc) for n in h["need"].split()) if w), "")
    need = h.get("need") or ""
    kind, _, sp = need.partition(":")
    if h.get("pay") == "temp":
        put_state(temp=40)
    if kind == "tcond":
        x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"conditions": [{"key": sp.split(",")[0]}]}), OGRE))
    if need == "rage":
        put_state(toggles={"rage": True})
    elif kind == "mark":
        if not sp.endswith("*") and not any(s["key"] == sp for s in SM.specs(calc, ("stance",))):
            return f"облика {sp} у героя нет"
        put_state(marks=[{"id": "t1", "k": "other", "t": "облик", "sp": sp.replace("*", "fire"), "src": MKEY}, {"id": "t3", "k": "resist", "t": "облик", "sp": sp, "dt": "fire", "src": MKEY}][:2 if h.get("dt") == "mark" and "*" not in sp else 1])
    elif kind == "tmark":
        own = any((s.get("tmark") or {}).get("sp", s["key"]) == sp for s in SM.specs(calc, ("act",)) if s.get("tmark")) or \
            any(x_["key"] == sp and x_.get("tmark") for x_ in calc["fx"].get("on_hit") or [])
        if not own:
            return f"метку {sp} никто не ставит"
        x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"marks": [{"id": "t2", "k": "other", "t": "метка", "sp": sp, "src": MKEY}]}), OGRE))
    return ""


def arm(h, srcs):
    """Чем бить, чтобы добавка подошла."""
    when = h.get("when", "weapon")
    if when.startswith("name:"):
        return next((s["sel"] for s in srcs if s["name"] == when[5:]), None)
    if when == "unarmed":
        return next((s["sel"] for s in srcs if s.get("srd") == "unarmed"), None) or next(s["sel"] for s in srcs if s["sel"].startswith("src-melee="))
    if when in ("spell", "cantrip"):
        return "src-spell=fire-bolt"
    return f"src-weapon={BOW}" if when == "ranged" else f"src-weapon={SWORD}"


def check_hit(who, h, calc, presets, srcs):
    fresh()
    why = ready(h, calc)
    if why:
        return note(who, why)
    src, full = arm(h, srcs), dict({p[0]: p[2] for p in presets}, hd=HD)
    if h.get("vs"):
        x("UPDATE combatants SET monster=? WHERE id=?", (next(f"srd:{m['id']}" for m in bestiary.SRD if m.get("type_key") == h["vs"][0]), OGRE))
        x("UPDATE combatants SET hp=500, hp_max=500 WHERE id=?", (OGRE,))
    try:
        return hit_once(who, h, presets, src, full)
    finally:
        x("UPDATE combatants SET monster='srd:ogre' WHERE id=?", (OGRE,)) if h.get("vs") else None


def hit_once(who, h, presets, src, full):
    low = (h.get("by_slot") or {}).get("low", 1)
    aid = "fx:" + h["key"] + (f":{low}" if h.get("by_slot") or h.get("up") else "")          # за самую малую ячейку; «сколько костей» — одну
    if not src:
        return note(who, f"атаки {h['when'][5:]} у героя нет: {[s['name'] for s in srcs]}")
    d1 = "20" if "crit" in (h.get("need") or "").split() else "19"
    r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": MKEY, "target": OKEY, "src": src, "d1": d1, "d2": d1, "picked": "1"}).get_json()
    if not r or not r.get("hit"):
        return note(who, f"атака не прошла: {r}")
    row = next((a_ for a_ in r["addons"] if a_["id"] == aid), None)
    if not row and low > 1:          # ячеек такого круга ещё нет
        return
    if not row or not row["ok"]:
        return note(who, f"строки «После попадания» нет: {row}")
    if h.get("dice") and not row["dice"] or row["dice"] and row["dice"] != str(h["dice"]) and h["dice"] not in ("weapon", "hd") and not (h.get("by_slot") and not h["dice"]):
        note(who, f"кости {row['dice']} вместо {h['dice']}")
    if h.get("dt") and not row["dtype"]:
        note(who, f"вид урона пуст ({h['dt']})")
    data = {"csrf_token": pl.t, "actor": MKEY, "type": "attack", "src_sel": src, "desc": "Удар", "econ": "action", "effect": "damage", "amount": "9", "dtype": "колющий",
            "atk_id": str(r["id"]), "override": "1", "addon": (["sneak"] if h.get("sneak") else []) + [aid]}
    if h.get("heal"):
        data["back_" + aid] = "4"
    if (h.get("save") or {}).get("gate"):
        data["sv_" + aid] = "4"
    back = pl.post(f"/campaign/{cid}/action", data=data)
    done["hit"] += 1
    s, o, tail = st(), foe(), log(4)
    if back.status_code != 302 or h["name"] not in tail:
        return note(who, f"удар с добавкой не записан ({back.status_code}): {tail}")
    if h.get("res") and left(s, h["res"], full.get(h["res"])) != full.get(h["res"], 0) - h.get("n", 1):
        note(who, f"счётчик {h['res']}: было {full.get(h['res'])}, осталось {left(s, h['res'], full.get(h['res']))}, тратится {h.get('n', 1)}")
    if h.get("by_slot") and not (s["slots_used"].get(str(low)) or s["pact_used"]):
        note(who, f"ячейка не потрачена: {s['slots_used']}")
    if h.get("cond") and not any(k["key"] == h["cond"] for k in o.get("conditions") or []):
        note(who, f"состояния {h['cond']} на цели нет: {o.get('conditions')}")
    if h.get("tmark") and not any(k.get("sp") == h["key"] for k in o.get("marks") or []):
        note(who, f"метки на цели нет: {o.get('marks')}")
    if (h.get("tmark") or {}).get("spd") and speed_with(o) == 30:
        note(who, f"скорость цели не изменилась: {o.get('marks')}")
    if h.get("save"):
        g = (q("SELECT * FROM group_saves ORDER BY id DESC") or [None])[0]
        if not g:
            return note(who, f"спасброска цели нет: {tail}")
        gs = json.loads(g["data"])
        if gs["ab"] != h["save"]["ab"] or gs["dc"] != int(h["save"]["dc"]):
            note(who, f"спасбросок {gs['ab']} {gs['dc']} вместо {h['save']}")
        for act in ("fail", "apply"):
            gm.post(f"/gsave/{g['id']}/gm", data={"csrf_token": gm.t, "action": act, "row": OKEY})
        o = foe()
        if h["save"].get("cond") and not any(c.get("key") == h["save"]["cond"] for c in o.get("conditions") or []):
            note(who, f"провал: состояния {h['save']['cond']} нет")
        if h["save"].get("tmark") and not any(k.get("sp") == h["key"] for k in o.get("marks") or []):
            note(who, "провал: метки спасброска нет")
        if (h["save"].get("tmark") or {}).get("spd") and speed_with(o) == 30:
            note(who, f"провал: скорость цели не изменилась: {o.get('marks')}")
    if h.get("per", "turn") == "turn":            # раз в ход: второй удар того же хода — строка закрыта
        r = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": MKEY, "target": OKEY, "src": src, "d1": d1, "d2": d1, "picked": "1"}).get_json()
        row = next((a_ for a_ in (r or {}).get("addons") or [] if a_["id"] == aid), None)
        if row and row["ok"]:
            note(who, "«раз в ход», а второй раз в тот же ход можно")


# ------------------------------------------------------------------ реакции
def check_react(who, s, presets):
    full = dict({p[0]: p[2] for p in presets}, hd=HD)
    for whose in (s.get("on") or "me").split():
        fresh(rage="rage" in (s.get("need") or ""))
        x("UPDATE combats SET turn=2")          # ход огра
        put_state(hp=60 if whose == "me" else 60)
        victim = MKEY if whose == "me" else EKEY
        if s.get("half") == "hp":          # только пока хитов не больше половины
            put_state(hp=5)
        if s.get("mate"):          # урон примет призванное существо: пусть оно будет в бою
            x("DELETE FROM combatants WHERE name = 'Призванный'")
            x("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, monster, extra) SELECT combat_id, 'enemy', 'Призванный', 1, 24, 24, 90, 'srd:swarm-of-rats', ? FROM combatants WHERE id = ?",
              (json.dumps({"owner": MKEY, "comp": s["mate"]}), OGRE))
        if s.get("own"):
            put_state(marks=[{"id": "t1", "k": "other", "t": "облик", "sp": s["own"], "src": MKEY}])
        if s.get("foe"):
            x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"marks": [{"id": "t2", "k": "other", "t": "метка", "sp": s["foe"], "src": MKEY}]}), OGRE))
        if s.get("foe_vs"):
            x("UPDATE combatants SET monster=?, hp=500, hp_max=500 WHERE id=?", (next(f"srd:{m['id']}" for m in bestiary.SRD if m.get("type_key") == s["foe_vs"][0]), OGRE))
        d1, extra = ("20" if "crit" in (s.get("need") or "") else "2" if "miss" in (s.get("need") or "") else "19"), {}
        if "mode" in (s.get("need") or ""):
            put_state(ch=T if whose == "me" else E, conditions=[{"key": "restrained", "rounds": None}])
            extra = {"d2": "18"}
        if s.get("dts") and s.get("any") and not set(s["dts"].split("+")) & {"slash", "pierce", "bludg"}:          # только стихии: урон без броска атаки
            r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OKEY, "type": "other", "desc": "Стихия", "econ": "free", "effect": "damage", "amount": "9",
                                                         "dtype": CR.DTYPE_RU[s["dts"].split("+")[0]], "target": victim}) and None
        else:
            r = gm.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": gm.t, "actor": OKEY, "target": victim, "src": "src-monster=1", "d1": d1}, **extra)).get_json()
        x("UPDATE combatants SET monster='srd:ogre' WHERE id=?", (OGRE,)) if s.get("foe_vs") else None
        prompts = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "reaction"]
        offer = next((o for p in prompts for o in p["offers"] if o["id"] == "fx:" + s["key"]), None)
        if not offer:
            note(f"{who} [{whose}]", f"реакцию не предлагают: {[o['id'] for p in prompts for o in p['offers']]} {r and r.get('text')} {r and r.get('error')}")
            continue
        p = prompts[-1]
        j = pl.post(p["url"], data={"csrf_token": pl.t, "choice": "fx:" + s["key"], "d": "3"}, headers={"X-Requested-With": "fetch"})
        done["react"] += 1
        if j.status_code != 200 or not (j.get_json() or {}).get("ok", True):
            note(f"{who} [{whose}]", f"ответ не принят: {j.status_code} {j.get_data(as_text=True)[:160]}")
            continue
        if s.get("effect") == "act":
            page = pl.get(j.get_json()["href"] or "/").get_data(as_text=True)
            if s["act"] not in page:
                note(f"{who} [{whose}]", f"готовое действие {s['act']} не открылось: {j.get_json()}")
        if s.get("res") and s.get("effect") == "soak":          # сколько забрать из запаса, решает урон
            if left(st(), s["res"], full.get(s["res"])) != max(0, full.get(s["res"], 0) - 9):
                note(f"{who} [{whose}]", f"запас {s['res']} забрал не весь урон: {left(st(), s['res'], None)}")
        elif s.get("res") and left(st(), s["res"], full.get(s["res"])) != full.get(s["res"], 0) - s.get("n", 1):
            note(f"{who} [{whose}]", f"счётчик {s['res']}: было {full.get(s['res'])}, осталось {left(st(), s['res'], full.get(s['res']))}")
        econ = json.loads(q("SELECT econ FROM combatants WHERE id=?", (ME,))[0]["econ"] or "{}")
        if not econ.get("reaction") and not s.get("free"):
            note(f"{who} [{whose}]", f"реакция не потрачена: {econ}")


# ------------------------------------------------------------------ триггеры
def check_trigger(who, t, presets):
    full = dict({p[0]: p[2] for p in presets}, hd=HD)
    if t["on"] == "zero":
        fresh()
        put_state(hp=5)
        gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OKEY, "type": "other", "desc": "Дубина", "econ": "free", "effect": "damage", "amount": "9", "dtype": "дробящий", "target": MKEY})
        s = st()
        done["trig"] += 1
        if t["name"] not in log(4):
            note(who, f"в журнале нет строки о падении до 0: {log(4)}")
        if t.get("keep") and any(c["key"] == "unconscious" for c in s["conditions"]):
            note(who, "потерял сознание, хотя платить есть чем")
        if t.get("keep"):          # следующий свой ход: плата списана, а когда платить нечем — без сознания
            x("UPDATE combats SET turn=2")
            gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
            if left(st(), t["keep"][0], full.get(t["keep"][0])) != full.get(t["keep"][0], 0) - t["keep"][1]:
                note(who, f"в начале хода не заплачено: {log(4)}")
        if t.get("do") == "one" and (s["hp"] != 1 or left(s, t["res"], full.get(t["res"])) != full.get(t["res"], 0) - 1):
            note(who, f"вместо 0 должен остаться 1 хит: {s['hp']}, счётчик {left(s, t['res'], None)}")
    elif t["on"] == "spend":
        fresh()
        with A.app.test_request_context():
            s, ch = A.load_char_state(T), A.get_character(T)
            if t.get("gain"):          # копилка начинается с нуля
                s["resources"] = [dict(r, cur=0) for r in s["resources"]]
            said = A.spend_resource(s, A.char_ctx(ch), t["res"], 1)[0]
        done["trig"] += 1
        if t.get("temp") and not s["temp"] or t.get("stance") and not any(k.get("sp") == t["stance"] for k in s["marks"]) or t.get("gain") and not said.count("+"):
            note(who, f"потрачено — ничего: {said}")
    elif t["on"] == "hurt":
        fresh()
        put_state(hp=60, temp=0)
        gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": OKEY, "type": "other", "desc": "Туман", "econ": "free", "effect": "damage", "amount": "9",
                                                 "dtype": CR.DTYPE_RU[t["dts"][0]] if t.get("dts") else "огонь", "target": MKEY})
        done["trig"] += 1
        if not st()["temp"]:
            note(who, f"урон записан — ничего: {log(4)}")
    elif t["on"] == "init":
        fresh()
        if t.get("res"):
            put_state(resources=[{"key": p[0], "name": p[1], "max": p[2], "cur": 0, "reset": p[3]} for p in presets if p[0] == t["res"]])
        x("UPDATE combatants SET initiative=NULL WHERE id=?", (ME,))
        try:
            gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{ME}": "20"})
        except Exception as e:          # noqa: BLE001 — в проверке ошибка сервера приходит исключением
            x("UPDATE combatants SET initiative=20 WHERE id=?", (ME,))
            return note(who, f"бросок инициативы падает: {type(e).__name__} {e}")
        done["trig"] += 1
        if t.get("res") and left(st(), t["res"], 0) != (t.get("n") or full[t["res"]]):
            note(who, f"счётчик {t['res']} не вернулся: {left(st(), t['res'], 0)} {log(3)}")
        if t["name"] not in log(4):
            note(who, f"в журнале нет строки об инициативе: {log(3)}")
    elif t["on"] == "slay":
        fresh()
        if t.get("names"):                # только названным оружием: здесь добивают без оружия
            return
        if t.get("res"):
            put_state(resources=[{"key": p[0], "name": p[1], "max": p[2], "cur": 0, "reset": p[3]} for p in presets if p[0] == t["res"]])
        x("UPDATE combatants SET hp=3, monster=? WHERE id=?", (next((f"srd:{m['id']}" for m in bestiary.SRD if t.get("vs") and m.get("type_key") == t["vs"][-1] and bestiary.cr_value(m.get("cr")) >= 1), "srd:ogre"), OGRE))
        pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": MKEY, "type": "other", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "9", "dtype": "рубящий", "target": OKEY})
        done["trig"] += 1
        x("UPDATE combatants SET monster='srd:ogre' WHERE id=?", (OGRE,))
        if t.get("stance"):
            if not any(k.get("sp") == t["stance"] for k in st()["marks"]):
                note(who, f"добил врага — облика {t['stance']} нет: {log(4)}")
        elif t["name"] not in log(8):
            note(who, f"добил врага — ничего: {log(4)}")
    elif t["on"] == "foe_turn_start":
        fresh()
        if t.get("tmark"):          # только враг под своей меткой
            x("UPDATE combatants SET state=? WHERE id=?", (json.dumps({"marks": [{"id": "t2", "k": "other", "t": "метка", "sp": t["tmark"], "src": MKEY}]}), OGRE))
        if t.get("stance"):
            put_state(marks=[{"id": "t1", "k": "other", "t": "облик", "sp": t["stance"], "src": MKEY}])
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
        done["trig"] += 1
        if t["name"] not in log(6):
            note(who, f"начало хода врага — ничего: {log(6)}")
    elif t["on"] == "turn_start":
        fresh()
        if t.get("stance"):
            put_state(marks=[{"id": "t1", "k": "other", "t": "облик", "sp": t["stance"], "src": MKEY}])
        x("UPDATE combats SET turn=2")
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
        done["trig"] += 1
        if t["name"] not in log(6):
            note(who, f"начало своего хода — ничего: {log(6)}")


def levels(sub):
    """Уровни, где у архетипа появляется или растёт умение, и 20-й."""
    return sorted({f[0] for f in sub["features"]} | {20})


def plans(sub):
    """Герои для проверки: (уровень, выбор, чьи кнопки жать — None: свои у умений архетипа, иначе id варианта). Каждый вариант
    каждого выбора — отдельный герой: на первом уровне, где выбор есть, и на 20-м."""
    out = [(lvl, {}, None) for lvl in levels(sub)]
    for f in sub["features"]:
        for p in f[3].get("picks", []):
            for it in D_options(p["set"]):
                keys = keys_of(it.get("fx"))
                if keys:
                    need = it.get("req") or {}
                    also = {need["chosen"][0]: [need["chosen"][1]]} if need.get("chosen") else {}
                    out += [(lvl, dict(also, **{p["set"]: [it["id"]]}), keys) for lvl in sorted({max(f[0], need.get("lvl") or 0), 20})]
    return out


def keys_of(fx, kinds=("stance", "act", "on_hit", "react", "trigger")):
    return {s["key"] for one in fx_list(fx) for k in kinds for s in one.get(k) or []}


def fight(*classes, part=(0, 1)):
    for cls in classes:
        for sub in [s for s in S.SUBCLASSES[cls] if s.get("hb")][part[0]::part[1]]:
            pressed = {}          # кнопка с уровнем не изменилась — второй раз не нажимаем
            for lvl, choices, wanted in plans(sub):
                d = hero(cls, sub["id"], lvl, choices)
                calc = D.compute(d)
                presets = D.resource_presets(d, calc)
                PILE[:] = [{"key": p[0], "name": p[1], "max": p[2], "cur": p[2], "reset": p[3]} for p in presets if p[3] == "zero"]
                win, dc0 = window()
                want = wanted or set().union(*[keys_of(f[3].get("fx")) for f in sub["features"] if f[0] <= lvl])
                mine = {s["key"] for s in SM.specs(calc) if s.get("with_") != "zero"} & want          # облик от 0 хитов проверяет свой триггер
                who = f"{cls}/{sub['name']} {lvl}" + (f" {choices}" if choices else "")
                rest = [(k, s) for k in ("on_hit", "react", "trigger") for s in calc["fx"].get(k) or [] if s["key"] in want]
                if wanted and lvl == 20 and not mine and not rest:
                    note(who, f"вариант выбран, а механики {sorted(want)} у героя нет")
                shown = {m["key"] for v in win.values() for m in v["mech"]}
                auto = {s["key"]: s for s in SM.specs(calc, ("stance",)) if s.get("with_") and s["key"] in mine}
                for k, s in auto.items():
                    if pressed.get(("with", k)) != s:
                        pressed[("with", k)] = s
                        check_with(f"{who} «{s['name']}» (само, {s['with_']})", s, presets)
                mine -= set(auto)
                if mine - shown:
                    note(who, f"кнопок нет в окне: {sorted(mine - shown)}")
                for name, v in win.items():
                    for m in v["mech"]:
                        look = dict(m, dc=None, left=None)
                        if pressed.get(m["key"]) == look:
                            continue
                        pressed[m["key"]] = look
                        for opt in (m["opts"] or [None]) if m["key"] in mine else []:
                            press(f"{who} «{name}» → {m['name']}" + (f" ({opt[1]})" if opt else ""), name, v["econ"], m, opt, dc0, calc, presets)
                srcs = attacks() if any(k == "on_hit" for k, _ in rest) else []
                for k, spec in rest:
                    look = {a_: b_ for a_, b_ in spec.items() if a_ != "save"}
                    if pressed.get((k, spec["key"])) == look:
                        continue
                    pressed[(k, spec["key"])] = look
                    name = f"{who} «{spec['name']}»"
                    if k == "on_hit":
                        check_hit(name + " (удар)", spec, calc, presets, srcs)
                    elif k == "react":
                        check_react(name + " (реакция)", spec, presets)
                    else:
                        check_trigger(name + f" ({spec['on']})", spec, presets)
    print(f"нажато: умений-действий {done['act']}, обликов {done['stance']}, со спасброском {done['save']}, ударов {done['hit']}, реакций {done['react']}, триггеров {done['trig']}; ошибок {len(bad)}")
    assert not bad, f"{len(bad)} ошибок"
    print("ALL OK")


def D_options(set_id):
    from turntables import class_options as CO
    return CO.OPTIONS[set_id].get("items") or []


def fx_list(fx):
    from turntables import class_options as CO
    return CO._fx_list(fx)
