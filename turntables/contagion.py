"""«Заражение» (5 круг): попадание отравляет, в конце каждого хода цели — спасбросок Телосложения. Три успеха — заклинание кончилось,
три провала — на 7 дней выбранная заклинателем болезнь. Снимает её всё, что лечит болезни (turntables/spell_effects.py, DISEASES).

Счёт и болезнь живут метками заклинания на существе: sp «contagion-try» (wins, fails, frm — какая болезнь) и «contagion».
rf — помехи (turntables/marks.py; atk:str и atk:dex — атаки от этой характеристики), cnd — состояние, vul — уязвимость ко всему урону.
"""
from turntables import marks as M

DAYS7 = 7 * 1440
NEED = 3
ILLS = {
    "blinding": ("Слепотуха", "слепота, помеха на проверки и спасброски Мудрости", {"rf": "dis:ab:wis dis:sv:wis", "cnd": "blinded"}),
    "mindfire": ("Воспаление разума", "помеха на проверки и спасброски Интеллекта, в бою — как под «Смятением»",
                 {"rf": "dis:ab:int dis:sv:int", "note": "в бою ведёт себя как под «Смятением»: 1к10 в начале хода"}),
    "flesh": ("Гниение плоти", "помеха на проверки Харизмы, уязвимость ко всему урону", {"rf": "dis:ab:cha", "vul": 1}),
    "filth": ("Грязевая лихорадка", "помеха на проверки, спасброски и атаки от Силы", {"rf": "dis:ab:str dis:sv:str dis:atk:str"}),
    "seizure": ("Припадок", "помеха на проверки, спасброски и атаки от Ловкости", {"rf": "dis:ab:dex dis:sv:dex dis:atk:dex"}),
    "slimy": ("Склизкая смерть", "помеха на проверки и спасброски Телосложения, от урона — ошеломление", {"rf": "dis:ab:con dis:sv:con"}),
}


def _of(st, sp):
    return next((m for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") == sp), None)


def trying(st, cond="poisoned"):
    """Метка счёта, если это спасбросок именно от «Заражения»."""
    return _of(st, "contagion-try") if cond == "poisoned" else None


def score(m):
    return f"успехов {m.get('wins') or 0}, провалов {m.get('fails') or 0}"


def _title(m):
    return f"Заражение — {score(m)}; решают три"


def drop(st, *sps):
    gone = [m for m in st.get("marks") or [] if m["k"] == "spell" and m.get("sp") in (sps or ("contagion-try", "contagion"))]
    st["marks"] = [m for m in st.get("marks") or [] if m not in gone]
    M.drop_linked(st, gone)
    return gone


def tidy(st):
    """Отравление сняли — считать больше нечего. Зовёт tracker.normalize."""
    if _of(st, "contagion-try") and not any(c["key"] == "poisoned" for c in st["conditions"]):
        st["marks"] = [m for m in st["marks"] if m.get("sp") != "contagion-try"]


def start(T, st, ctx, pub, ill, dc, notes, **kw):
    """Атака попала: отравление и счёт спасбросков. kw — срок и заклинатель."""
    ill = ill if ill in ILLS else next(iter(ILLS))
    drop(st, "contagion-try")
    T.add_condition(st, ctx, "poisoned", None, None, notes, {"ab": "con", "dc": dc, "when": "end"})
    if not any(c["key"] == "poisoned" for c in st["conditions"]):
        return
    m = M.add(st, "spell", "Заражение", same=False, sp="contagion-try", frm=ill, cnd="poisoned", wins=0, fails=0, **kw)
    m["t"] = _title(m)
    notes.append(f"{pub}: «Заражение» — три провала закрепят болезнь ({ILLS[ill][0]}), три успеха прогонят её.")


def save(st, ctx, m, ok, what, notes, proof=""):
    """Итог спасброска в конце хода. proof — почему существо не болеет."""
    m["wins" if ok else "fails"] = (m.get("wins" if ok else "fails") or 0) + 1
    m["t"] = _title(m)
    line = f"{what} {'выдержан' if ok else 'провален'}"
    if (m.get("wins") or 0) >= NEED:
        drop(st, "contagion-try")
        notes.append(f"{line} — «Заражение» закончилось, отравление снято.")
    elif (m.get("fails") or 0) >= NEED:
        drop(st, "contagion-try", "contagion")
        name, text, kw = ILLS.get(m.get("frm")) or next(iter(ILLS.values()))
        if proof:
            notes.append(f"{line}. Отравление прошло, болезнь не берёт: {proof}.")
            return
        M.add(st, "spell", f"{name} — {text}", same=False, sp="contagion", frm=m.get("frm"),
              **{k: m[k] for k in ("mins", "ends", "src", "src_name") if m.get(k) is not None}, **kw)
        if kw.get("cnd") and all(c["key"] != kw["cnd"] for c in st["conditions"]):
            st["conditions"].append({"key": kw["cnd"], "rounds": None})
        notes.append(f"{line}. Отравление сменилось болезнью: {name} — {text}. Срок — 7 дней.")
    else:
        notes.append(f"{line} — «Заражение»: {score(m)}.")


def hurt(T, st, ctx, notes):
    """«Склизкая смерть»: от урона — ошеломление до конца своего следующего хода."""
    m = _of(st, "contagion")
    if m and m.get("frm") == "slimy" and all(c["key"] != "stunned" or (c.get("until") or {}).get("who") == "self" for c in st["conditions"]):
        T.add_condition(st, ctx, "stunned", None, {"who": "self", "when": "end", "skip": 0, "label": "до конца его следующего хода"}, notes)


def own_turn(st, who):
    """Начался ход самого существа: «до конца своего следующего хода» — это конец вот этого хода."""
    for c in st["conditions"]:
        if (c.get("until") or {}).get("who") == "self":
            c["until"] = dict(c["until"], who=who)
