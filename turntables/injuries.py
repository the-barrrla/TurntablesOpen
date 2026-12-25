"""«Длительные травмы» (Руководство Мастера, гл. 9): к20 по таблице, рана остаётся в листе, пока её не вылечат.

Настройка кампании (inj), по умолчанию выключена. Моменты, места, кого касается и сколько раз за бой — тоже настройки кампании
(turn_panel.DEFAULTS: w_*, p_*). Кнопка «Травма» у Мастера есть при включённом правиле всегда.

Как идёт рана. Трекер сообщает правилам, что случилось (tracker.Ctx.tell → wounds.wound_hook → a.injury_event): «хиты упали до 0»,
«провал спасброска от смерти на 5+», «крит», «провал массивного урона». Подошёл момент — в состоянии появляется ожидание
st["inj"] = [{"id", "stage", "why", …}]:
  ask  — Мастер решает: дать к20, выбрать рану или пропустить;
  roll — к20 за героя вписывает игрок (за НПС и врага — Мастер);
  loss — выпали глаз, рука или нога: Мастер оставляет или меняет на ужасный шрам (w_loss);
  got  — игроку показана его рана, ждём «Понятно»;
  dash — хромой взял Рывок: спасбросок Ловкости Сл 10;
  med  — долгий отдых с гноящейся раной: Медицина Сл 15 у лучшего лекаря отряда.
Окна открывает static/live.js (injury_live), рисует static/wounds.js; карточки Мастера — templates/_injury_cards.html.

Сама травма — метка из встроенной таблицы «Длительные травмы» (src table:injuries, sp inj-…), её помехи и скорость считает
turntables/marks.py. Поля метки: frm — откуда рана, days — дней покоя прошло, med — успехов Медицины, pr — есть протез.
Перед действием с внутренней травмой или сломанными рёбрами — спасбросок Телосложения (injury_act), он хранится в econ["inj"].

Подключение: install(app_module) из turntables/combat_plus.py, после wounds.
"""
import json
import re
import time

from flask import abort, request

from turntables import dnd_data as D
from turntables import marks as M
from turntables import tracker
from turntables import world_calendar as wcal
from turntables.random_tables_data import BUILTIN

DAYS, MED, MED_DC, DASH_DC = 10, 10, 15, 10
LOSS = ("inj-eye", "inj-arm", "inj-leg")          # потеря части тела: Мастер может заменить на шрам
OPEN = ("ask", "roll", "loss")                    # рана ещё решается: второй такой же вопрос не нужен
ACT_DC = {"inj-internal": 15, "inj-ribs": 10}     # спасбросок Телосложения перед действием
PAIRS = {"inj-eye": "Обоих глаз уже нет", "inj-arm": "Обеих рук уже нет", "inj-leg": "Обеих ног уже нет"}


def _w(lo, hi, sp, at, name, fx, cure, heal):
    return {"lo": lo, "hi": hi, "sp": sp, "at": at, "name": name, "fx": fx, "cure": cure, "heal": heal}


REGEN, SIX, ANY = "Заклинание «Регенерация»", "Магическое лечение 6 круга и выше", "Любое магическое лечение"
# к20 → травма: at — место на силуэте (FX.woundFigure), heal — какая магия лечит (regen | six | any)
WOUNDS = (
    _w(1, 1, "inj-eye", "head", "Потеря глаза", ["▼ Помеха на Внимательность, когда нужно зрение", "▼ Помеха на дальнобойные атаки"], REGEN, "regen"),
    _w(2, 2, "inj-arm", "arm", "Потеря руки", ["Двуручное оружие недоступно", "В руках только один предмет"], REGEN, "regen"),
    _w(3, 3, "inj-leg", "leg", "Потеря ноги", ["Скорость вдвое меньше, нужен костыль или протез", "После Рывка падает ничком",
                                               "▼ Помеха на Ловкость, когда нужно равновесие"], REGEN, "regen"),
    _w(4, 4, "inj-limp", "leg", "Хромота", ["Скорость меньше на 5 фт.", "После Рывка спасбросок Ловкости Сл 10, провал: падает ничком"], ANY, "any"),
    _w(5, 7, "inj-internal", "belly", "Внутренняя травма", ["Перед действием в бою спасбросок Телосложения Сл 15",
                                                            "Провал: действие потеряно, реакций нет до начала следующего хода"], ANY + " или 10 дней покоя", "any"),
    _w(8, 10, "inj-ribs", "ribs", "Сломанные рёбра", ["Перед действием в бою спасбросок Телосложения Сл 10",
                                                      "Провал: действие потеряно, реакций нет до начала следующего хода"], ANY + " или 10 дней покоя", "any"),
    _w(11, 13, "inj-scar", "face", "Ужасный шрам", ["▼ Помеха на Убеждение", "▲ Преимущество на Запугивание"], SIX, "six"),
    _w(14, 16, "inj-fester", "belly", "Гноящаяся рана", ["Каждые сутки максимум хитов меньше на 1", "Максимум дошёл до 0: смерть"],
       ANY + " или 10 успехов Медицины Сл 15", "any"),
    _w(17, 20, "inj-small", "face", "Небольшой шрам", ["Никаких последствий, только память о бое"], SIX, "six"),
)
BY_SP = {w["sp"]: w for w in WOUNDS}
ACTS = {r[3]["sp"]: r[3] for t in BUILTIN if t["key"] == "injuries" for r in t["rows"] if len(r) > 3 and r[3]}
# момент → (настройка, откуда рана)
MOMENTS = {"zero": ("w_zero", "Хиты упали до 0"), "death": ("w_death", "Провал спасброска от смерти"),
           "crit": ("w_crit", "Критический удар"), "shock": ("w_shock", "Провал спасброска от массивного урона"), "gm": ("", "Решение Мастера")}
HEAL_FEATURE = re.compile(r"наложение рук|сохранение жизни|исцел|целебн|целительн", re.I)
HEAL_SPELLS = {"regenerate", "heal", "mass-heal", "power-word-heal"}       # лечат, даже если хитов не вписали
KIT = re.compile(r"набор (целителя|лекаря)", re.I)                         # бинты и мази — не магия


def wound_of(d20):
    return next(w for w in WOUNDS if w["lo"] <= d20 <= w["hi"])


def is_wound(m):
    return m.get("sp") in BY_SP


def cures(w, level, spell=""):
    """Лечит ли такая магия эту рану: level — круг ячейки (0 — зелье или умение)."""
    return spell == "regenerate" or w["heal"] == "any" or w["heal"] == "six" and level >= 6


MED_ASK = "Одна проверка в сутки, нужно десять успехов."


def install(a):
    app, get_db = a.app, a.get_db

    def rules_of(cid):
        return a.combat_rules_of(cid)

    def new_id(st):
        return max([x["id"] for x in st["inj"]] + [int(time.time() * 1000)]) + 1

    def wait(st, stage, **kw):
        st["inj"].append(dict(kw, id=new_id(st), stage=stage))
        return st["inj"][-1]

    def drop_open(st):
        st["inj"] = [x for x in st["inj"] if x["stage"] not in OPEN]

    # ---------------- момент наступил ----------------
    def in_chase(cid, akey):
        db = get_db()
        r = db.execute("SELECT data FROM chases WHERE campaign_id = ?", (cid,)).fetchone()
        d = json.loads(r["data"]) if r else {}
        if d.get("on") and any(x.get("key") == akey and not x.get("out") for x in d.get("runners") or []):
            return True
        for m in db.execute("SELECT settings FROM campaign_maps WHERE campaign_id = ? AND settings LIKE '%\"chase\"%'", (cid,)):
            ch = json.loads(m["settings"] or "{}").get("chase") or {}
            toks = [x.get("tok") for x in ch.get("runners") or [] if not x.get("out") and x.get("tok")] if ch.get("on") else []
            if toks and db.execute(f"SELECT 1 FROM vtt_tokens WHERE actor = ? AND id IN ({','.join('?' * len(toks))})", (akey, *toks)).fetchone():
                return True
        return False

    def threat(cid, rules, akey, moment, text, st, ctx):
        """Грозит ли травма: момент, место, кого касается, сколько раз за бой — по настройкам кампании."""
        if not rules.get("inj") or not akey:
            return
        if ctx.dead or ctx.is_pc and st["death"]["f"] >= 3:          # погиб: рана уже ни к чему
            drop_open(st)
            return
        kind = akey.partition(":")[0]
        if kind == "npc" and rules["w_who"] == "heroes" or kind == "en" and rules["w_who"] != "all":
            return
        if not (rules[MOMENTS[moment][0]] or kind == "npc" and moment == "zero"):       # НПС упал — спросить Мастера всегда
            return
        if any(x["stage"] in OPEN for x in st["inj"]):
            return
        cb, row = a.combat_row_of(cid, akey)
        if not rules["p_fight" if row is not None else "p_chase" if in_chase(cid, akey) else "p_trap"]:
            return
        if row is not None and rules["w_cap"] == "1" and st.get("inj_cb") == cb["id"]:
            return
        wait(st, "ask", why=moment, text=text)

    def event(name, cid, rules, akey, st, ctx, info, notes):
        """Событие трекера (крючок wounds.wound_hook)."""
        if name == "hurt" and info["was"] and not info["now"] or name == "zero":
            threat(cid, rules, akey, "zero", "Хиты упали до 0.", st, ctx)
        elif name == "death" and info["total"] <= 5:
            threat(cid, rules, akey, "death", f"Спасбросок от смерти: {info['total']}, провал на 5 и больше.", st, ctx)
        elif name == "crit":
            threat(cid, rules, akey, "crit", "Критический удар.", st, ctx)
        elif name == "shock-fail":
            threat(cid, rules, akey, "shock", "Спасбросок от массивного урона провален.", st, ctx)
        elif name == "fester" and rules.get("inj"):                  # сутки прошли: одна проверка Медицины
            st["inj"] = [x for x in st["inj"] if not (x["stage"] == "med" and x.get("mid") == info["mid"])]
            wait(st, "med", mid=info["mid"], text=MED_ASK)

    a.injury_event = event

    # ---------------- рана получена и вылечена ----------------
    def origin(cid, akey, why):
        """«Огр · Провал спасброска от смерти · 14 мирта 1492» — без склонений: имя стоит отдельно."""
        db = get_db()
        cb = a.combat_row_of(cid, akey)[0]
        by = db.execute("SELECT actor FROM combat_events WHERE campaign_id = ? AND combat_id = ? AND target_key = ? AND effect = 'damage'"
                        " AND actor != '' ORDER BY id DESC LIMIT 1", (cid, cb["id"], akey)).fetchone() if cb and why != "gm" else None
        wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        return " · ".join(x for x in (by["actor"] if by else "", MOMENTS.get(why, MOMENTS["gm"])[1],
                                      wcal.date_text(wt, a.cal_cfg(cid)) if wt is not None else "") if x)

    def gain(cid, akey, w, why, st, ctx, cb_id, pub):
        """Записать травму: метка со всеми помехами, сцена на телевизоре, окно владельцу. → строка для журнала."""
        act = ACTS.get(w["sp"]) or {"text": "Небольшой шрам"}
        eyes = w["sp"] == "inj-eye" and any(m.get("sp") == "inj-eye" for m in st["marks"])
        m = M.add(st, "other", act["text"], src="table:injuries", same=False, sp=w["sp"], frm=origin(cid, akey, why),
                  **{k: act[k] for k in ("rf", "spd", "note") if act.get(k)})
        drop_open(st)
        if eyes:                      # без второго глаза — ослеплён, пока не вернётся хоть один (marks.remove)
            m["cnd"] = "blinded"
            tracker.add_condition(st, ctx, "blinded", None, None, [])
        if cb_id:
            st["inj_cb"] = a.combat_row_of(cid, akey)[0]["id"]
        if ctx.is_pc and not akey.startswith("npc:"):          # напарнику своего окна «Вы получили травму» нет: она видна на его листе
            st["inj"] = [x for x in st["inj"] if x["stage"] != "got"]
            wait(st, "got", mid=m["id"])
            if w["sp"] != "inj-small":
                a.fx_event(cid, "tv-wound", who=pub, kind=w["sp"])
        return f"{pub}: длительная травма — {w['name'].lower()}" + (", второго глаза нет: ослеплён" if eyes else "")

    def heal_mark(st, m):
        """Травма прошла: метка снята, ожидания о ней тоже."""
        M.remove(st, m["id"])
        if m["sp"] == "inj-eye":              # один глаз снова видит — слепоты больше нет
            blind = [x for x in st["marks"] if x.get("sp") == "inj-eye" and x.pop("cnd", None)]
            M.drop_linked(st, [{"cnd": "blinded"}] if blind else [])
        st["inj"] = [x for x in st["inj"] if x.get("mid") != m["id"]]

    def magic(cid, st, ctx, level, spell, notes):
        """Магическое лечение снимает раны, которые им лечатся. → сняли ли что-нибудь."""
        if not rules_of(cid)["inj"]:
            return False
        done = [m for m in list(st["marks"]) if is_wound(m) and cures(BY_SP[m["sp"]], level, spell)]
        for m in done:
            heal_mark(st, m)
            notes.append(f"{ctx.name}: травма прошла — {BY_SP[m['sp']]['name'].lower()}.")
        return bool(done)

    def after_action(cid, kind, spell, level, label, healed, keys, actor, names, snap, pub_notes, gm_notes):
        """Конец записи действия: кого лечили магией (заклинание, зелье, чудесное умение) — тому снять излечимые раны."""
        magical = kind == "spell" or kind == "item" and not KIT.search(label or "") or kind == "feature" and HEAL_FEATURE.search(label or "")
        if not magical or not rules_of(cid)["inj"]:
            return
        for key in dict.fromkeys(list(healed) + ([k for k in keys if k in names] if spell in HEAL_SPELLS else [])):
            subj = actor[1] if key == actor[0] else a.subject_by_key(key, cid, snap)
            if subj and magic(cid, subj[0], subj[1], level, spell, gm_notes if subj[3] else pub_notes):
                subj[2]()

    a.injury_magic, a.injury_heal, a.injury_drop = magic, after_action, heal_mark

    def days_passed(cid, days):
        """Мастер подвинул календарь на целые дни: внутренняя травма и рёбра заживают за десять дней покоя, гноящаяся рана забирает хиты
        за каждые сутки (сама не убивает: последний хит остаётся, пока Мастер не решит) и ждёт столько же проверок Медицины."""
        if days <= 0 or not rules_of(cid)["inj"]:
            return
        db = get_db()
        who = [(a.load_char_state(ch["id"]), ch["name"], (lambda s, i=ch["id"]: a.save_char_state(i, s)), ch)
               for ch in a.load_characters("c.campaign_id = ?", (cid,))]
        who += [(a.load_npc_state(r["id"]), r["name"], (lambda s, i=r["id"]: a.save_npc_state(i, s)), None)
                for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))]
        for st, name, save, ch in who:
            rest = [m for m in st["marks"] if m.get("sp") in ACT_DC]
            for m in rest:
                m["days"] = min(DAYS, m.get("days", 0) + days)
                if m["days"] >= DAYS:
                    heal_mark(st, m)
                    line = f"{name}: травма прошла — {BY_SP[m['sp']]['name'].lower()}, десять дней покоя"
                    a.log_event(cid, line, kind="info", gm_only=ch is None)
                    if ch:
                        a.notify_owner(ch, line, a.url_for("character_view", cid=ch["id"]) + "#injuries")
            bad = next((m for m in st["marks"] if m.get("sp") == "inj-fester"), None) if ch else None
            if bad:
                hp = (ch["calc"]["hp"] or 1) + sum(m.get("add") or 0 for m in st["marks"] if m.get("sp") == "inj-fester")
                bad["add"] = (bad.get("add") or 0) - min(days, max(0, hp - 1))
                st["inj"] = [w for w in st["inj"] if w["stage"] != "med"]
                wait(st, "med", mid=bad["id"], n=min(days, MED), text=MED_ASK)
                a.log_event(cid, f"{name}: гноящаяся рана, максимум хитов меньше на {-bad['add']}", kind="info")
            if rest or bad:
                save(st)

    prev_moved = a.world_time_moved

    def time_moved(cid, old, new):
        prev_moved(cid, old, new)
        if old is not None and new is not None and new - old >= wcal.DAY:       # часы и дорога — не покой, только прыжок на дни
            days_passed(cid, (new - old) // wcal.DAY)

    a.world_time_moved = time_moved

    # ---------------- «Рывок» с больной ногой ----------------
    prev_fire = a.fire_turn_event

    def fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
        prev_fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)
        if when != "end":
            return
        db = get_db()
        row = db.execute("SELECT * FROM combatants WHERE id = ?", (who_row["id"],)).fetchone()
        akey = {"pc": f"pc:{who_row['ref_id']}", "npc": f"npc:{who_row['ref_id']}"}.get(who_row["kind"], f"en:{who_row['id']}")
        legs = [m for m in a.creature_state(akey).get("marks") or [] if m.get("sp") in ("inj-leg", "inj-limp")]
        if not legs or row is None:
            return
        cb = db.execute("SELECT * FROM combats WHERE id = ?", (who_row["combat_id"],)).fetchone()
        if not cb or not rules_of(cb["campaign_id"])["inj"] or not (json.loads(row["econ"] or "{}").get("dash") or field_dash(cb, akey)):
            return
        subj = a.combatant_subject(who_row, chars, npc_names, snap)
        if not subj:
            return
        st, ctx, save, gm = subj
        if any(c["key"] == "prone" for c in st["conditions"]) or not tracker.current_hp(st, ctx):
            return
        if any(m.get("sp") == "inj-leg" for m in legs):
            notes = gm_notes if gm else pc_notes
            tracker.add_condition(st, ctx, "prone", None, None, notes)
            notes.append(f"{ctx.name}: нет ноги, после Рывка падает ничком.")
        else:
            wait(st, "dash", text="После Рывка. Провал: падает ничком.")
        save()

    def field_dash(cb, akey):
        """Рывок, взятый на поле (vtt_play хранит его у фишки, не в econ). Вызывать до перехода хода."""
        order = a.combat_order(cb["id"])
        if not cb["map_id"] or not order:
            return False
        cur = order[min(cb["turn"], len(order) - 1)]["id"]
        for t in get_db().execute("SELECT move FROM vtt_tokens WHERE map_id = ? AND actor = ?", (cb["map_id"], akey)):
            mv = json.loads(t["move"] or "{}")
            if mv.get("dash") and [mv.get("c"), mv.get("r"), mv.get("t")] == [cb["id"], cb["round"], cur]:
                return True
        return False

    a.fire_turn_event = fire

    # ---------------- спасбросок перед действием ----------------
    def act_need(cid, akey, st=None, row=None):
        """Нужен ли сейчас спасбросок перед действием: {"dc", "name", "akey", "url"} или None. Один на каждое действие."""
        marks = [m for m in (st or a.creature_state(akey)).get("marks") or [] if m.get("sp") in ACT_DC]
        if not marks or not rules_of(cid)["inj"]:
            return None
        row = row if row is not None else a.combat_row_of(cid, akey)[1]
        if row is None or not a.combat_own_turn(cid, row["id"]) or a.defeated_info(row) is not None:
            return None
        econ = json.loads(row["econ"] or "{}")
        used, total = int(bool(econ.get("action"))) + int(bool(econ.get("action2"))), 2 if econ.get("surge") else 1
        if used >= total or int(econ.get("inj") or 0) > used:
            return None
        sp = max((m["sp"] for m in marks), key=ACT_DC.get)
        return {"dc": ACT_DC[sp], "name": BY_SP[sp]["name"], "akey": akey, "url": a.url_for("injury", cid=cid)}

    a.injury_act = act_need

    def arm_ban(cid, akey, sel):
        """Двуручное оружие с одной рукой: причина для окна «Действие» и панели хода или ''."""
        if not (sel or "").startswith(("src-weapon=", "src-monster=")) or \
                not any(m.get("sp") == "inj-arm" for m in a.creature_state(akey).get("marks") or []):
            return ""
        src = next((s for s in a.attack_sources(akey, cid) if s["sel"] == sel), None)
        two = False
        if src and src.get("item"):
            r = get_db().execute("SELECT data FROM items WHERE id = ?", (src["item"],)).fetchone()
            two = "two_handed" in (json.loads(r["data"] or "{}").get("props") or []) if r else False
        elif src:
            w = a.disarm_weapon_of(src["name"])
            two = bool(w and "two_handed" in (w.get("props") or []))
        return "нет руки, двуручное оружие недоступно" if two else ""

    a.injury_arm = arm_ban

    # ---------------- что показать ----------------
    def view(st, akey, cid):
        """Травмы для листа: место, название, что делает, чем лечится, счётчики."""
        out = []
        for m in st.get("marks") or []:
            if not is_wound(m):
                continue
            w = BY_SP[m["sp"]]
            fx = list(w["fx"])
            if m["sp"] == "inj-leg" and m.get("pr"):
                fx[0] = "Протез: скорость обычная"
            if m.get("cnd") == "blinded":
                fx.insert(0, "Второго глаза нет: ослеплён")
            if m["sp"] == "inj-fester" and m.get("add"):
                fx[0] += f", сейчас меньше на {-m['add']}"
            out.append({"id": m["id"], "sp": m["sp"], "at": w["at"], "name": w["name"], "fx": fx, "cure": w["cure"], "frm": m.get("frm", ""),
                        "days": m.get("days", 0) if m["sp"] in ACT_DC else None, "med": m.get("med", 0) if m["sp"] == "inj-fester" else None,
                        "pr": bool(m.get("pr")) if m["sp"] == "inj-leg" else None})
        return out

    a.injury_view = view
    app.jinja_env.globals["injury_view"] = view
    app.jinja_env.globals["INJURIES"] = WOUNDS
    app.jinja_env.globals["hero_injuries"] = lambda ch: view(a.load_char_state(ch["id"]), f"pc:{ch['id']}", ch["campaign_id"])

    def medicine(ch):
        chk = a.check_lookup(ch, "sk:medicine")
        return sum(v for _, v in chk["parts"]) if chk else 0

    def healer_of(chars):
        """Кто лечит без магии — живой герой с лучшей Медициной."""
        alive = [c for c in chars if c["status"] == "alive"]
        return max(alive, key=medicine) if alive else None

    def waiting(cid, admin=True):
        """Все ожидания кампании: [(ключ, имя, состояние, герой или None)] — враги и НПС только Мастеру."""
        db, like = get_db(), '%"inj": [{%'
        rows = db.execute("SELECT s.character_id AS id, s.data FROM character_state s JOIN characters c ON c.id = s.character_id"
                          " WHERE c.campaign_id = ? AND s.data LIKE ?", (cid, like)).fetchall()
        npcs = db.execute("SELECT n.id, n.name, s.data FROM npc_state s JOIN npcs n ON n.id = s.npc_id"
                          " WHERE n.campaign_id = ? AND s.data LIKE ?", (cid, like)).fetchall()
        foes = db.execute("SELECT r.id, r.name, r.state AS data FROM combatants r JOIN combats b ON b.id = r.combat_id"
                          " WHERE b.campaign_id = ? AND r.kind = 'enemy' AND r.state LIKE ?", (cid, like)).fetchall() if admin else []
        chars = a.load_characters("c.campaign_id = ?", (cid,)) if rows or npcs else []
        by = {c["id"]: c for c in chars}
        out = [(f"pc:{r['id']}", by[r["id"]]["name"], json.loads(r["data"]), by[r["id"]]) for r in rows
               if r["id"] in by and by[r["id"]]["status"] == "alive"]
        out += [(f"npc:{r['id']}", r["name"], json.loads(r["data"]), None) for r in npcs]
        out += [(f"en:{r['id']}", r["name"], json.loads(r["data"]), None) for r in foes]
        return out, chars

    def item(cid, akey, name, st, w, chars):
        """Одно ожидание — общее для окна и карточки Мастера."""
        out = {"key": f"inj-{akey}-{w['id']}-{w['stage']}", "type": "inj-" + w["stage"], "cid": cid, "akey": akey, "iid": w["id"], "name": name,
               "what": w.get("text", ""), "url": a.url_for("injury", cid=cid), "pc": akey.startswith("pc:")}
        m = next((x for x in st.get("marks") or [] if x.get("id") == w.get("mid")), None) if w.get("mid") else None
        if w["stage"] in ("got", "med") and (m is None or not is_wound(m)):
            return None                       # рану уже сняли
        if w["stage"] == "got":
            v = next(x for x in view(st, akey, cid) if x["id"] == m["id"])
            out.update(wound={k: v[k] for k in ("sp", "at", "name", "fx", "cure")})
        elif w["stage"] == "loss":
            out.update(d20=w.get("n"), wound=wound_of(w["n"])["name"])
        elif w["stage"] == "med":
            h = healer_of(chars)
            if h is None:
                return None
            out.update(dc=MED_DC, bonus=medicine(h), have=m.get("med", 0), healer=h["name"], healer_id=h["id"], healer_owner=h["owner_id"], hero_id=h["id"])
        elif w["stage"] == "dash":
            ch = next((c for c in chars if akey == f"pc:{c['id']}"), None)
            chk = a.check_lookup(ch, "sv:dex") if ch else None
            out.update(dc=DASH_DC, bonus=sum(v for _, v in chk["parts"]) if chk else None, adv=bool(chk and chk["adv"]), dis=bool(chk and chk["dis"]))
        return out

    def live(cid, uid, admin, enter, act=""):
        """Окна для /live. Мастеру — решения и броски за НПС и врагов; броски героев — их игрокам (у Мастера для них карточка)."""
        out = []
        if not rules_of(cid)["inj"]:
            return out
        rows, chars = waiting(cid, admin)
        for akey, name, st, ch in rows:
            if st.get("shock") or st.get("conc_check"):       # по очереди: сначала потрясение и концентрация
                continue
            for w in st.get("inj") or []:
                it = item(cid, akey, name, st, w, chars)
                if it is None:
                    continue
                owner = it["healer_owner"] if w["stage"] == "med" else ch["owner_id"] if ch else None
                if w["stage"] in ("ask", "loss"):
                    show = admin
                else:
                    show = owner == uid or admin and owner is None and w["stage"] != "got"
                if show:
                    if it["pc"] and w["stage"] != "med":
                        it["hero_id"] = ch["id"]
                    it.pop("healer_owner", None)
                    out.append(dict(it, can_enter=admin or enter or w["stage"] == "got"))
        if act and re.fullmatch(r"(pc|npc|en):\d+", act):     # открыто окно «Действие» этого участника
            kind, _, ref = act.partition(":")
            ch = next((c for c in a.load_characters("c.campaign_id = ?", (cid,)) if c["id"] == int(ref)), None) if kind == "pc" else None
            need = act_need(cid, act) if admin or ch and ch["owner_id"] == uid else None
            if need:
                row = a.combat_row_of(cid, act)[1]
                econ = json.loads(row["econ"] or "{}")
                out.append({"key": f"inj-act-{row['id']}-{a.combat_turn_key(a.combat_row_of(cid, act)[0])}-{int(bool(econ.get('action')))}",
                            "type": "inj-act", "cid": cid, "akey": act, "name": ch["name"] if ch else row["name"] or "", "wound": need["name"], "dc": need["dc"],
                            "bonus": a.con_bonus_of(ch) if ch else None, "url": need["url"], "can_enter": admin or enter, "pc": ch is not None,
                            **({"hero_id": ch["id"]} if ch else {})})
        return out

    a.injury_live = live

    def cards(cid):
        """Карточки Мастера на «Отряде»: что решить и кто сейчас бросает."""
        if not a.is_admin() or not rules_of(cid)["inj"]:
            return []
        rows, chars = waiting(cid)
        its = [item(cid, akey, name, st, w, chars) for akey, name, st, _ in rows for w in st.get("inj") or [] if w["stage"] != "got"]
        return [x for x in its if x]

    app.jinja_env.globals["injury_cards"] = cards

    # ---------------- ответы ----------------
    def d20_of(f):
        v = f.get("n", "")
        return int(v) if v.isdigit() and 1 <= int(v) <= 20 else None

    def too_many(st, w):
        return PAIRS[w["sp"]] if w["sp"] in PAIRS and sum(m.get("sp") == w["sp"] for m in st["marks"]) >= 2 else ""

    @app.route("/campaign/<int:cid>/injury", methods=["POST"])
    @a.login_required
    def injury(cid):
        """Всё о травмах одним адресом. key — чья, iid — какое ожидание, mid — какая травма.
        Игрок: roll (n — выпавшее на к20), seen, act, dash, med (res — ok | fail).
        Мастер: new (sp — рана, пусто — дать к20), give, pick (sp), skip, keep, scar, heal, step (by), pr."""
        f = request.form
        c = a.get_campaign(cid)
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        key, do, admin, res = f.get("key", ""), f.get("do", ""), a.is_admin(), f.get("res", "")
        PLAYER = ("roll", "seen", "act", "dash", "med")
        if not re.fullmatch(r"(pc|npc|en):\d+", key) or do not in PLAYER + ("new", "give", "pick", "skip", "keep", "scar", "heal", "step", "pr") \
                or do in ("act", "dash", "med") and res not in ("ok", "fail") or f.get("sp") and f["sp"] not in BY_SP:
            abort(400)
        if do not in PLAYER and not admin:
            abort(403)
        snap = a.Snapshot().combat(cid)
        subj = a.subject_by_key(key, cid, snap)
        if not subj:
            abort(404)
        st, ctx, save, gm_only, pub, cb_id = subj
        healer = healer_of(a.load_characters("c.campaign_id = ?", (cid,))) if do == "med" else None
        if not admin:
            if do == "seen":                    # «Понятно» — не бросок: закрыть своё окно можно и без права вносить данные
                own = db.execute("SELECT owner_id FROM characters WHERE id = ?", (key[3:],)).fetchone() if key.startswith("pc:") else None
                ok = own is not None and own["owner_id"] == a.current_user()["id"] or (a.pal_by_key(key, cid) or {}).get("lead") == a.current_user()["id"]
            else:
                ok = a.can_act_key(f"pc:{healer['id']}" if healer else key, c)
            if not ok:
                abort(403)
        w = next((x for x in st["inj"] if str(x["id"]) == f.get("iid")), None)
        m = M.find(st, f.get("mid", ""))
        stage = {"roll": ("roll",), "seen": ("got",), "dash": ("dash",), "med": ("med",), "give": ("ask",), "pick": ("ask", "roll"),
                 "keep": ("loss",), "scar": ("loss",), "skip": ("ask", "roll", "loss", "dash", "med")}.get(do)
        if stage and (w is None or w["stage"] not in stage) or do in ("heal", "step", "pr") and (m is None or not is_wound(m)):
            db.commit()                         # уже ответили с другого устройства
            return {"ok": True, "gone": True}
        lines, notes, quiet = [], [], gm_only
        why = w.get("why", "gm") if w else "gm"
        if do in ("new", "give") and not f.get("sp"):
            if do == "new":
                drop_open(st)
                w = wait(st, "roll", why="gm", text="Мастер просит бросок по таблице травм.")
            w["stage"] = "roll"
            lines.append(f"{pub}: к20 на длительную травму")
        elif do in ("new", "pick"):
            wd = BY_SP.get(f.get("sp"))
            if wd is None:
                abort(400)
            if too_many(st, wd):
                return {"ok": False, "error": too_many(st, wd) + ". Выберите другую рану."}, 409
            lines.append(gain(cid, key, wd, why, st, ctx, cb_id, pub))
        elif do == "roll":
            n = d20_of(f)
            if n is None:
                return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
            wd = wound_of(n)
            if too_many(st, wd):
                return {"ok": False, "error": too_many(st, wd) + ". Бросьте ещё раз."}, 409
            if wd["sp"] in LOSS and rules_of(cid)["w_loss"] == "ask":
                w.update(stage="loss", n=n)
                lines.append(f"{pub}: на к20 выпало {n}, решает Мастер")
            else:
                lines.append(gain(cid, key, wd, why, st, ctx, cb_id, pub) + f" (к20: {n})")
        elif do in ("keep", "scar"):
            lines.append(gain(cid, key, wound_of(w["n"]) if do == "keep" else BY_SP["inj-scar"], why, st, ctx, cb_id, pub))
        elif do in ("skip", "seen"):
            st["inj"] = [x for x in st["inj"] if x is not w]
            if do == "skip":
                quiet = True
                lines.append(f"{pub}: " + {"dash": "спасбросок после Рывка отменён", "med": "проверка Медицины пропущена"}.get(w["stage"], "травмы не будет"))
        elif do == "act":
            need = act_need(cid, key, st)
            if need is None:
                db.commit()
                return {"ok": True, "gone": True}
            econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (cb_id,)).fetchone()["econ"] or "{}")
            used = int(bool(econ.get("action")))
            econ["inj"] = used + 1
            tracker.mark_roll(st, "save", f.get("roll"), res == "ok")
            line = f"{pub}: {need['name'].lower()}, спасбросок Телосложения Сл {need['dc']} — "
            if res == "fail":
                econ["action2" if used else "action"] = True
                M.add(st, "other", "Травма: боль — нет реакций", src="inj:pain", sp="inj-pain", nr=1, until={"who": f"cb:{cb_id}", "when": "start", "skip": 0})
                lines.append(line + "провал, действие потеряно, реакций нет до начала следующего хода")
            else:
                lines.append(line + "выдержал")
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), cb_id))
        elif do == "dash":
            st["inj"] = [x for x in st["inj"] if x is not w]
            tracker.mark_roll(st, "save", f.get("roll"), res == "ok")
            lines.append(f"{pub}: хромота, спасбросок Ловкости Сл {DASH_DC} после Рывка — " + ("выдержал" if res == "ok" else "провал, падает ничком"))
            if res == "fail":
                tracker.add_condition(st, ctx, "prone", None, None, [])
        elif do == "med":
            st["inj"] = [x for x in st["inj"] if x is not w]
            mm = M.find(st, w.get("mid"))
            who = healer["name"] if healer else "Лекарь"
            if mm is not None and res == "ok":
                mm["med"] = mm.get("med", 0) + 1
            have = mm.get("med", 0) if mm else 0
            if mm is not None and w.get("n", 1) > 1 and have < MED:         # прошло несколько суток — ещё проверка
                wait(st, "med", mid=w["mid"], n=w["n"] - 1, text=MED_ASK)
            lines.append(f"{who}: Медицина Сл {MED_DC}, гноящаяся рана ({pub}) — " + ("успех" if res == "ok" else "не помогло") + f", {have} из {MED}")
            if mm is not None and have >= MED:
                heal_mark(st, mm)
                lines.append(f"{pub}: травма прошла — гноящаяся рана.")
        elif do == "heal":
            heal_mark(st, m)
            lines.append(f"{pub}: травма снята Мастером — {BY_SP[m['sp']]['name'].lower()}")
        elif do == "step":
            field, top = ("med", MED) if m["sp"] == "inj-fester" else ("days", DAYS)
            if m["sp"] != "inj-fester" and m["sp"] not in ACT_DC:
                abort(400)
            m[field] = max(0, min(top, m.get(field, 0) + (1 if f.get("by") != "-1" else -1)))
            quiet = True
            lines.append(f"{pub}: {BY_SP[m['sp']]['name'].lower()} — " + ("Медицина" if field == "med" else "дни покоя") + f" {m[field]} из {top}")
            if m[field] >= top:
                heal_mark(st, m)
                lines, quiet = [f"{pub}: травма прошла — {BY_SP[m['sp']]['name'].lower()}"], gm_only
        elif do == "pr":
            if m["sp"] != "inj-leg":
                abort(400)
            m["pr"] = 0 if m.get("pr") else 1
            lines.append(f"{pub}: " + ("протез, скорость обычная" if m["pr"] else "протез снят, скорость вдвое меньше"))
        save()
        hidden = cb_id in a.hidden_combatants(cid) if cb_id else False
        a.log_event(cid, lines + notes, kind="action", gm_only=quiet or hidden, undo=snap.dump())
        a.bump(cid)
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return a.combat_back(cid)
