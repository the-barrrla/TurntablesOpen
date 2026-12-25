"""Манёвры из Руководства Мастера (гл. 9, «Опциональные действия»): пробежать сквозь врага, кувырок, толчок в сторону, взобраться на большее
существо и сбросить с себя того, кто взобрался. Три настройки кампании (pass, aside, climb), по умолчанию выключены.

Это общие действия с тем же окном состязания, что у «Захвата» и «Толчка» (turntables/common_actions.py). Итог — метка:
  pass  — путь сквозь этого врага открыт один раз до конца хода (поле пропускает фишку и снимает метку);
  cling — держится на враге: ездит с ним и бьёт его с преимуществом, пока не слезет или его не сбросят.
Фишки двигает поле (turntables/vtt_stunt.py): толчок — на соседнюю клетку; кто держится, ездит с существом и слезает, когда метка снята.
Подключение: install(app_module) из turntables/combat_plus.py, после disarm.
"""
from flask import g

from turntables import marks as M

SK = {"athletics": "Атлетика", "acrobatics": "Акробатика"}
ROLL = {"athletics": "Атлетику", "acrobatics": "Акробатику"}
BOTH = ("athletics", "acrobatics")
# чем бросает начавший, чем отвечает цель, каким правилом включается, чем тратится, что даст успех
CONTEST = {
    "grapple": dict(a=("athletics",), t=BOTH, foot="Успех сам поставит «Схвачен»."),
    "shove": dict(a=("athletics",), t=BOTH, foot="Успех сам поставит «Сбит с ног» или сдвинет фишку на поле."),
    "overrun": dict(a=("athletics",), t=("athletics",), rule="pass", econ="bonus", does="пробегает сквозь врага", say="пробегает сквозь вас", foot="Успех один раз пропустит сквозь эту цель до конца хода."),
    "tumble": dict(a=("acrobatics",), t=("acrobatics",), rule="pass", econ="bonus", does="проскальзывает кувырком", say="проскальзывает мимо вас", foot="Успех один раз пропустит сквозь эту цель до конца хода."),
    "climb": dict(a=BOTH, t=("acrobatics",), rule="climb", econ="action", does="взбирается", say="взбирается на вас", foot="Успех: герой держится на цели, ездит с ней и бьёт её с преимуществом."),
    "throw": dict(a=("athletics",), t=BOTH, rule="climb", econ="action", does="сбрасывает с себя", say="сбрасывает вас с себя", foot="Успех сбросит цель на соседнюю клетку."),
}
STUNTS = ("overrun", "tumble", "climb", "throw")
SIDES = {"left": "влево", "right": "вправо"}


def install(a):
    app = a.app

    def rule_on(cid, key):
        return bool(a.combat_rules_of(cid).get(key))

    def cling_of(c):
        """За кого держится участник (ключ) или пусто."""
        return next((m.get("vs") for m in (c or {}).get("marks") or [] if m["k"] == "cling"), "")

    def actions_for(cid, akey="", fight=True):
        """Общие действия кампании: правила Руководства Мастера — только включённые; «Сбросить» — когда на существе кто-то держится."""
        out = []
        for x in base_for(cid):
            rule = CONTEST.get(x[0], {}).get("rule")
            if rule and (not fight or not rule_on(cid, rule)):
                continue
            if x[0] == "throw" and not (akey and held_by(cid, akey)):
                continue
            if x[0] == "climb" and akey and cling_of(a.combat_creature(akey, cid)):
                continue
            out.append(x)
        return out

    def held_by(cid, akey):
        """Кто держится на этом участнике боя: [ключ]."""
        if not rule_on(cid, "climb"):
            return []
        cs = a.combat_state(cid)
        return [e["akey"] for e in (cs["entries"] if cs else []) if any(m["k"] == "cling" and m.get("vs") == akey for m in e.get("marks") or [])]

    base_for = a.common_actions_for
    a.common_actions_for = actions_for
    app.jinja_env.globals.update(common_actions_for=actions_for, contest_ui=lambda k: CONTEST.get(k), aside_on=lambda cid: rule_on(cid, "aside"))

    def setup(cid, kind, att, tgt, shove="", ask=""):
        """Правила состязания для пары: навыки сторон, режим броска начавшего, предупреждение."""
        spec, big = CONTEST.get(kind) or CONTEST["shove"], a.size_of_creature(tgt) - a.size_of_creature(att)
        mode, why, warn = "", "", ""
        if kind == "overrun" and big:
            mode, why = ("dis", "цель крупнее") if big > 0 else ("adv", "цель мельче")
        elif kind == "shove" and shove in SIDES:
            mode, why = "dis", "толчок в сторону"
        if kind == "climb" and big < 1:
            warn = "Взбираются только на существо крупнее себя."
        elif kind == "throw" and cling_of(tgt) != att["key"]:
            warn = f"{tgt['name']} не держится на этом существе."
        skill = ask if ask in spec["a"] else max(spec["a"], key=lambda s: a.skill_of_creature(att, s))
        return {"skill": skill, "a_name": SK[skill], "a_bonus": a.skill_of_creature(att, skill), "a_all": {s: a.skill_of_creature(att, s) for s in spec["a"]},
                "t_skills": list(spec["t"]), "mode": mode, "why": why, "warn": warn}

    def problem(cid, akey, f):
        """Чего не хватает форме манёвра — до записи действия, чтобы не потратить ход впустую."""
        kind = f.get("common", "")
        if kind not in STUNTS:
            return "Толчок в сторону выключен в настройках кампании." if kind == "shove" and f.get("shove_mode") in SIDES and not rule_on(cid, "aside") else ""
        if not rule_on(cid, CONTEST[kind]["rule"]):
            return "Этот манёвр выключен в настройках кампании."
        if a.combat_row_of(cid, akey)[1] is None:
            return "Манёвр работает только в бою."
        att, tgt = a.combat_creature(akey, cid), a.combat_creature(f.get("ct_target", ""), cid)
        if not att or not tgt or akey == f.get("ct_target"):
            return "Выберите цель."
        s = setup(cid, kind, att, tgt)
        two = s["mode"] and not (f.get("ct_d2") or "").strip().isdigit()
        return s["warn"] or ("Впишите к20 своей проверки." if not (f.get("ct_d1") or "").strip().isdigit() else "Впишите оба к20." if two else "")

    def later(akey, tkey, mode):
        """Толчок сдвинет фишку после записи в журнал: отмена на поле вернёт и её."""
        g.stunt_shove = (akey, tkey, mode)

    def after(cid, log_id):
        job = g.pop("stunt_shove", None)
        if job and log_id:
            a.vtt_shove(cid, log_id, *job)

    def skills(kind):
        return CONTEST.get(kind, CONTEST["shove"])["t"]

    def live(p):
        """Окну броска цели: чем отвечать и что происходит (у «Захвата» и «Толчка» — свои слова в static/live.js)."""
        spec = CONTEST.get(p.get("kind"), {})
        return {"can": list(skills(p.get("kind"))), **({"title": a.common_names[p["kind"]], "say": spec["say"]} if spec.get("say") else {})}

    def say(p, hid):
        """Строка ожидающего броска в карточке боя."""
        spec = CONTEST.get(p.get("kind"), CONTEST["shove"])
        total = "" if hid else f" ({p.get('a_name') or 'Атлетика'} {p.get('a_total')})"
        does = spec.get("does") or ("хватает" if p.get("kind") == "grapple" else "толкает")
        return f"{p.get('actor_name', '')} {does}{total} — бросьте {' или '.join(ROLL[s] for s in spec['t'])}"

    def finish(cid, kind, att_name, akey, tkey, pub, totals, snap, a_st=None):
        """Итог манёвра: метка начавшему или долой с цели. a_st — состояние начавшего, если действие ещё не сохранено."""
        won, name = totals[0] > totals[1], {"overrun": "пробежать сквозь врага", "tumble": "кувырок", "climb": "взобраться", "throw": "сбросить с себя"}[kind]
        head = f"{att_name}: {name}, {pub}: {totals[0]} против {totals[1]}"
        if not won:
            return head + " — не вышло"
        subj = None if a_st is not None and kind != "throw" else a.subject_by_key(tkey if kind == "throw" else akey, cid, snap)
        st = a_st if subj is None else subj[0]
        if kind == "throw":
            st["marks"] = [m for m in st.get("marks") or [] if m["k"] != "cling"]
            res = "больше не держится"
        elif kind == "climb":
            st["marks"] = [m for m in st.get("marks") or [] if m["k"] != "cling"]
            M.add(st, "cling", f"Держится на цели: {pub}", src=akey, vs=tkey, vs_name=pub)
            res = "держится на цели"
        else:
            row = a.combat_row_of(cid, akey)[1]
            M.add(st, "pass", f"Путь сквозь: {pub}", src=akey, vs=tkey, vs_name=pub, uses=1, until={"who": f"cb:{row['id']}", "when": "end", "skip": 0} if row else None)
            res = "путь открыт до конца хода"
        if subj is not None:
            subj[2]()
        return f"{head} — {res}"

    def econ_of(kind, econ):
        """Чем платит манёвр: бонусным, пока оно не потрачено, иначе действием."""
        return "bonus" if CONTEST.get(kind, {}).get("econ") == "bonus" and not (econ or {}).get("bonus") else "action"

    def links(cid, akey, tkey, ft, reach=5):
        """Захват, толчок и манёвры против выбранного врага — кнопками под атаками в карточке на поле: [(вид, имя)]."""
        att, tgt = a.combat_creature(akey, cid), a.combat_creature(tkey, cid)
        big = a.size_of_creature(tgt) - a.size_of_creature(att)
        out = [(k, n) for k, n, _ in actions_for(cid, akey) if k in CONTEST and k != "disarm"]
        if cling_of(att) == tkey:
            out = [z for z in out if z[0] in ("grapple", "shove")]          # уже на этом существе: пробегать сквозь него незачем
        return [(k, n) for k, n in out if ft <= (reach if k in ("grapple", "shove") else 5)
                and not (k in ("grapple", "shove") and big > 1 or k == "climb" and big < 1 or k == "throw" and cling_of(tgt) != akey)]

    a.stunt_on, a.stunt_setup, a.stunt_problem, a.stunt_finish = rule_on, setup, problem, finish
    a.stunt_links, a.stunt_later, a.stunt_after, a.stunt_skills = links, later, after, skills
    a.stunt_live, a.stunt_say, a.stunt_econ = live, say, econ_of
