"""Подсказки черт в тот момент, когда они нужны: сами бросок не меняют, а напоминают о праве, которое есть у героя.

  roll(ch, kind)      — к броску к20 (окна атаки, проверок и спасбросков, static/roll-extras.js): «Бездонная удача» союзника при «1»,
                        «Хаотическая вспышка» при «1» и «20»;
  adv(calc, ability)  — к атаке с преимуществом: «Эльфийская точность»;
  reasons(calc, rows) — помеха дальнобойной атаке, которой у героя нет: враг вплотную («Знаток огнестрельного оружия»,
                        «Эксперт в арбалетах»), дальняя дистанция («Меткий стрелок»);
  spells(ch)          — к выбранному заклинанию: строки «Особенности ваших заклинаний» и черты, меняющие накладывание.
"""
from turntables import dnd_data as D

NO_CLOSE = ("gunner", "crossbow_expert")
CHAOS = "к4: 1 — Боевая ярость, 2 — Поле разрушения, 3 — Свободный, 4 — Воющие ветры; записать — «Умение» → «Хаотическая вспышка»"


def has(calc, fid):
    return fid in (calc.get("feat_ids") or [])


def adv(calc, ability):
    return f"«{D.feat_called(calc, 'elven_accuracy', 'Эльфийская точность')}»: одну из двух к20 можно перебросить." \
        if has(calc, "elven_accuracy") and ability in ("dex", "int", "wis", "cha") else ""


def reasons(calc, rows):
    """Причины помехи, которые черта снимает, — прочь; что именно снято, говорит строка подсказки."""
    drop, notes = set(), []
    who = next((f for f in NO_CLOSE if has(calc, f)), None)
    if who:
        drop |= {"close", "f-close"}
        if any(r["id"] == "f-close" for r in rows):
            notes.append(f"враг вплотную, но помехи нет («{D.feat_called(calc, who, D.FEATS_BY_ID[who]['name'])}»)")
    if has(calc, "sharpshooter"):
        drop.add("long")
    return [r for r in rows if r["id"] not in drop], notes


def spells(ch):
    """[{t, en | dt | atk}]: подсказка видна у заклинания с этим именем, видом урона или броском атаки."""
    calc, out = ch["calc"], []
    for t in (calc.get("fx") or {}).get("spell_notes") or []:
        dt = next((k for k, n in DT_RU.items() if t.lower().startswith(f"урон ({n}")), "")
        if t.startswith("Мистический заряд:"):
            out.append({"t": t.split(":", 1)[1].strip(), "en": "Eldritch Blast"})
        elif dt:
            out.append({"t": t, "dt": dt})
        elif t.startswith("Пламя Флегетоса"):
            out.append({"t": t + "; после заклинания с уроном огнём можно окутать себя пламенем — «Умение»", "dt": "fire"})
        elif t.startswith("Эльфийская точность"):
            out.append({"t": t, "atk": 1})
    if has(calc, "spell_sniper"):
        out.append({"t": f"«{D.feat_called(calc, 'spell_sniper', 'Меткие заклинания')}»: дистанция вдвое больше, укрытие на половину и на три четверти не мешает", "atk": 1})
    if has(calc, "telekinetic"):
        twice = (D.spell_by_en("Mage Hand") or {}).get("id") in (ch["data"].get("spell_ids") or [])
        out.append({"t": f"«{D.feat_called(calc, 'telekinetic', 'Телекинетик')}»: без слов и жестов, рука может быть невидимой"
                    + ("; дистанция 60 фт. вместо 30" if twice else "; если заговор у вас уже был — дистанция 60 фт. вместо 30"), "en": "Mage Hand"})
    return out


DT_RU = {"fire": "огонь", "cold": "холод", "acid": "кислота", "lightning": "электричество", "thunder": "звук", "poison": "яд",
         "necrotic": "некротич", "radiant": "излучение", "force": "силовое", "psychic": "псих"}


def install(a):
    def lucky_friends(ch):
        """Кто в отряде может реакцией дать перебросить «1»: черта «Бездонная удача», не дальше 30 футов, если есть поле."""
        cid, out = ch["campaign_id"], []
        if not cid:
            return out
        for o in a.load_characters("c.campaign_id = ? AND c.id != ? AND c.status = 'alive'", (cid, ch["id"])):      # чужих тайных героев тут нет
            if not has(o["calc"], "bountiful_luck"):
                continue
            if ((a.field_pair(cid, f"pc:{o['id']}", f"pc:{ch['id']}") or {}).get("ft") or 0) <= 30:
                out.append(o["name"])
        return out

    def roll(ch, kind=""):
        out = [{"on": "one", "reroll": 1, "name": "Бездонная удача", "text": f"«Бездонная удача» ({n}): реакцией союзник даёт перебросить эту «1»"} for n in lucky_friends(ch)]
        if has(ch["calc"], "cohort_of_chaos") and kind in ("atk", "save", ""):
            out.append({"on": "edge", "name": "Хаотическая вспышка", "text": "Хаотическая вспышка, " + CHAOS})
        return out

    a.feat_roll_hints = roll
    a.app.jinja_env.globals["feat_spell_tips"] = spells
