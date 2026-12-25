"""Бой и правила (что взять из BG3 и 5e 2014): окно броска атаки, крит, причины преимущества
и помехи, урон из нескольких видов с сопротивлениями цели.

Кости настоящие: игрок вписывает выпавшее, сайт складывает, сравнивает с КД и сам применяет последствия. Игрок видит
только «Попадание» или «Промах» — без КД и шанса; Мастер видит всё (и каждую попытку — строкой лога только для себя).

Подключение: install(app_module) в конце app.py; SCHEMA и upgrade(db) вызывает init_db.
Правила без базы — turntables/combat_rules.py, метки — turntables/marks.py.
"""
import json
import time

from flask import abort, request

from turntables import ac_effects
from turntables import action_win
from turntables import auras as AU
from turntables import combat_rules as CR
from turntables import counterspell as _CS
from turntables import daily_tags as DT
from turntables import feat_hints as FH
from turntables import hero_gifts
from turntables import magic_items
from turntables import marks as M
from turntables import multiclass as MC
from turntables import spell_adds
from turntables import subclass_mech as SM
from turntables import subclass_triggers as _TR

from turntables import afflictions as _AF
from turntables import group_saves as _GS
from turntables import monsters_plus as _MP
from turntables import explore_plus as _EX
from turntables import items_plus as _IP
from turntables import party_chase as _PC
from turntables import poisons as _PS
from turntables import reactions as _RA
from turntables import resources_plus as _RS
from turntables import spell_numbers as _SN

SCHEMA = _SN.SCHEMA + _GS.SCHEMA + _RA.SCHEMA + _MP.SCHEMA + _RS.SCHEMA + _IP.SCHEMA + _PC.SCHEMA + _EX.SCHEMA + _AF.SCHEMA + _PS.SCHEMA + _CS.SCHEMA + """
CREATE TABLE IF NOT EXISTS attack_rolls (       -- броски атаки из окна «⚡ Действие»: итог ждёт записи действия
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    actor       TEXT NOT NULL,
    target      TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',
    used        INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
"""
ROLL_TTL = 30 * 60        # секунд: бросок атаки годится для записи действия полчаса


def upgrade(db):
    from turntables import moon
    moon.upgrade(db)
    cols = lambda t: {r[1] for r in db.execute(f"PRAGMA table_info({t})")}
    if "extra" not in cols("combatants"):
        db.execute("ALTER TABLE combatants ADD COLUMN extra TEXT NOT NULL DEFAULT '{}'")   # застигнут, легендарные, хозяин…
    if "extra" not in cols("combats"):
        db.execute("ALTER TABLE combats ADD COLUMN extra TEXT NOT NULL DEFAULT '{}'")      # общий ход героев, логово…
    if "grp" not in cols("roll_requests"):
        db.execute("ALTER TABLE roll_requests ADD COLUMN grp INTEGER NOT NULL DEFAULT 0")      # групповая проверка (1.38)
        db.execute("ALTER TABLE roll_requests ADD COLUMN meta TEXT NOT NULL DEFAULT '{}'")    # «Скрытность отряда против…»
    if "combat_rules" not in cols("campaigns"):
        db.execute("ALTER TABLE campaigns ADD COLUMN combat_rules TEXT NOT NULL DEFAULT '{}'")  # настройки боя (turn_panel.py)


def jload(s, d=None):
    try:
        v = json.loads(s or "")
    except (TypeError, ValueError):
        return {} if d is None else d
    return v if v is not None else ({} if d is None else d)


def install(a):
    app, get_db = a.app, a.get_db

    def right_now(ch, st):
        """Что сейчас так — для сопротивлений с условием: концентрация, щит, тяжёлый доспех. Без таких умений вещи не читаем."""
        out = {"conc"} if st.get("conc") else set()
        if any(w in str(x).lower() for x in ((ch["calc"].get("fx") or {}).get("resist") or ()) for w, k in CR.NOW_WORDS if k != "conc"):
            for i in a.load_items(ch["id"]):
                if i.get("qty", 1) > 0 and i["data"].get("equipped"):
                    out |= {"shield"} if i["kind"] == "shield" else {"heavy"} if i["data"].get("armor_cat") == "heavy" else set()
            out |= {"drake"} if a.mate_near(ch, "drake") else set()          # дрейк выведен в бой и жив
        return out

    # ---------------- кто есть кто ----------------
    def foe_ac(ac, sb, st, cid):
        """КД врага и НПС с заклинаниями на них: «Щит веры», «Замедление», «Подточить доспех»."""
        if CR.to_int(ac) is None or not st.get("ac_effects"):
            return ac
        note = ((sb or {}).get("ac_note") or "").lower()
        return ac_effects.over(CR.to_int(ac), ((sb or {}).get("ab") or [10] * 6)[1] // 2 - 5, ac_effects.clean(a.live_ac(st, cid)), bool(note) and "природн" not in note and note != "щит")[0]

    a.foe_ac = foe_ac

    def creature(key, cid):
        """Сведения о существе для окна броска: имя, состояния, метки, КД, защиты, состояние трекера."""
        db = get_db()
        kind, _, ref = key.partition(":")
        if not ref.isdigit():
            return None
        ref = int(ref)
        out = {"key": key, "kind": kind, "ac": None, "defenses": CR.empty_defenses(), "calc": None, "mon": None, "cb": None}
        if kind == "pc":
            ch = next(iter(a.load_characters("c.id = ? AND c.campaign_id = ?", (ref, cid))), None)
            if not ch:
                return None
            st = a.load_char_state(ch["id"])
            out.update(name=ch["name"], st=st, calc=ch["calc"], ch=ch, ac=CR.to_int(a.character_ac(ch, st)["value"]),
                       owner=ch["owner_id"])
        elif kind == "npc":
            row = db.execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (ref, cid)).fetchone()
            if not row:
                return None
            st = a.load_npc_state(ref)
            out.update(name=row["name"] if a.is_admin() or a.pal_mine(row) else a.npc_display(row), st=st, npc=row,
                       ac=CR.to_int(jload(row["data"]).get("ac")), pal=AU.mate(cid, key))
            side = a.pal_of(row)
            if side:                    # напарник (turntables/sidekicks.py): свой статблок, а не поля карточки
                out.update(sidekick=side, mon=side["sb"], sb=side["sb"], ac=a.pal_ac(side, st, cid)[0], owner=side["lead"])
        elif kind == "en":
            cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
            row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (ref, cb["id"])).fetchone() if cb else None
            if not row:
                return None
            st = a.tracker.normalize(jload(row["state"]))
            own = jload(row["extra"]).get("sb")          # статблок спутника из листа героя: зверь следопыта сильнее волка из бестиария
            mon = (own or a.bestiary.get(row["monster"], db)) if row["monster"] else None
            out.update(name=row["name"], st=st, mon=mon, ac=row["ac"] if row["ac"] is not None else (mon or {}).get("ac"), row=row,
                       pal=AU.mate(cid, key), sb=mon or own)
            if out["sb"]:                          # статблок бестиария или спутника из листа героя
                out["defenses"] = CR.monster_defenses(out["sb"])
            out["ac"] = foe_ac(out["ac"], out["sb"], st, cid)
            boss = jload(row["extra"])
            if boss.get("rage") and str(boss.get("owner", "")).startswith("pc:") and (a.load_char_state(int(boss["owner"][3:])).get("toggles") or {}).get("rage"):
                out["defenses"]["res"]["all"] |= CR.PHYS          # «Разделённая ярость»: пока хозяин в ярости
            CR.mark_defenses(out["defenses"], st.get("marks"))       # «Каменная кожа», «Защита от энергии» на враге
        else:
            return None
        if kind == "npc" and not out.get("sidekick"):
            out["ac"] = foe_ac(out["ac"], None, out["st"], cid)
        st = out["st"]
        out["conds"] = {c["key"] for c in st["conditions"]}
        out["marks"] = st.get("marks") or []
        if kind == "pc":
            out["defenses"] = CR.pc_defenses(out["calc"], out["conds"], out["marks"], raging=bool(st.get("toggles", {}).get("rage")), now=right_now(out["ch"], st))
            AU.defend(out["defenses"], out["ch"], st)
        elif kind == "npc":
            if out.get("sidekick"):
                out["defenses"] = CR.monster_defenses(out["mon"])
                CR.mark_defenses(out["defenses"], out["marks"])
            else:
                out["defenses"] = CR.pc_defenses({}, out["conds"], out["marks"])
        if out.get("pal"):          # НПС отряда, спутник: ауры героев рядом
            AU.defend(out["defenses"], out["pal"])
            if out["ac"] is not None:
                out["ac"] = AU.armored(out["ac"], out["pal"])
        return out

    a.combat_creature = creature

    def foe_facts(c):
        """Цель для строк «После попадания»: сколько у неё хитов сейчас (в облике — хиты облика), ранена ли она, что это за существо,
        можно ли её испугать; None — неизвестно."""
        if c is None:
            return {}
        st, row, cimm = c["st"], c.get("row"), (c.get("mon") or {}).get("cimm") or []
        if row is not None:
            hp, top = row["hp"] if row["hp"] is not None else row["hp_max"], row["hp_max"]
        else:
            ctx = a.char_ctx(c["ch"]) if c["kind"] == "pc" else a.npc_ctx(c["npc"])
            hp, top = a.tracker.current_hp(st, ctx), a.tracker.max_hp(st, ctx)
        cimm = " ".join([cimm] if isinstance(cimm, str) else map(str, cimm))
        return {"hp": int(st["form"].get("hp") or 0) if st.get("form") else hp, "hurt": hp < top if hp is not None and top else None,
                "race": (c.get("mon") or {}).get("type_key") or ("humanoid" if c["kind"] == "pc" else None),
                "fearless": any(w in cimm for w in ("испуг", "все состояния")) if c.get("mon") else None}

    def companion_magic(akey):
        """Спутник с магическим природным оружием («Могущественный призыватель» пастыря, turntables/companions.py)."""
        if not (akey.startswith("en:") and akey[3:].isdigit()):
            return False
        row = get_db().execute("SELECT extra FROM combatants WHERE id = ?", (int(akey[3:]),)).fetchone()
        return bool(row and jload(row["extra"]).get("magic"))

    def form_magic(akey):
        """«Природный удар» Круга Луны: атаки в облике зверя — магические."""
        ch = a.get_character(int(akey[3:])) if akey.startswith("pc:") and akey[3:].isdigit() else None
        if not ch or MC.sub_lv(ch["calc"], "druid", "moon", "Природный удар") < 6:
            return False
        form = a.load_char_state(ch["id"]).get("form") or {}
        return form.get("kind") == "wild" and (a.bestiary.get(form.get("ref") or "", get_db()) or {}).get("type_key") == "beast"

    def sources(akey, cid):
        """Чем может атаковать участник: [{sel, name, bonus, dmg, dtype, melee, ranged, magical, crit_from, extra}]."""
        opts = a.actor_options(akey, cid)
        out = []
        if opts.get("is_pc"):
            calc = opts["ch"]["calc"]
            crit_from = ((calc.get("fx") or {}).get("atk") or {}).get("crit", 20)
            items = {i["id"]: i for i in a.load_items(opts["ch"]["id"])}
            worn = magic_items.worn_hits(items.values())          # пальто, татуировка: заряды к удару любым оружием
            for h in worn:
                if h.get("pay") == "hd":          # корона Несущего Гнев: платят Костью Хитов, самой крупной из оставшихся
                    die, _, n, _ = a.hit_dice_info(opts["ch"], a.load_char_state(opts["ch"]["id"]))
                    h.update(dice=f"1к{die}", left=n)
            for w in opts["weapons"]:
                it = items.get(w["id"]) if isinstance(w["id"], int) else None
                d = (it or {}).get("data") or {}
                ranged = bool(d.get("ranged") or it is None and w.get("ranged"))
                props = d.get("props") or []
                out.append({"sel": f"src-weapon={w['id']}", "name": w["name"], "bonus": CR.to_int(w["to_hit"], 0), "dmg": w["damage"],
                            "vers": w.get("versatile") or "", "dtype": w.get("dtype") or "", "melee": not ranged, "ranged": ranged,
                            "thrown": "thrown" in props, "magical": bool(d.get("magic") or any(t.get("mag") for t in DT.active(d))), "heavy": "heavy" in props,          # и «Благословение кузницы»
                            "finesse": "finesse" in props or any(t.get("fin") for t in DT.active(d)), "light": "light" in props or w.get("srd") in ((calc.get("fx") or {}).get("light") or ()), "proficient": bool(w.get("proficient", True)),
                            "ability": w.get("ability", "str"), "ammo": "ammunition" in props and not any(t.get("noammo") for t in DT.active(d)),
                            "silver": bool(d.get("silvered") or any(t.get("sil") for t in DT.active(d))), "crit_from": crit_from, "extra": w.get("extra") or "",
                            "notes": w.get("notes") or [], "weapon": not w.get("spell"), "res": w.get("res") or "", "adv": w.get("adv") or "", "item": w["id"] if isinstance(w["id"], int) else None,
                            "srd": w.get("srd") or "", "mk": bool(w.get("mk")), "spell": bool(w.get("spell")), "reach": 10 if "reach" in props else 5, "range": w.get("range") or d.get("range") or "", "charge": magic_items.charge_hits(d), "worn": worn})      # посох ударов: заряды в удар
            mods = {x["id"]: a.dnd_data.mod(x["score"]) for x in calc["abilities"]}
            unarmed = next((w for w in opts["weapons"] if w.get("srd") == "unarmed"), None)
            for mid, mname in a.fx_hits.MELEE:
                bonus = CR.to_int(unarmed["to_hit"], 0) if unarmed else mods["str"] + calc.get("prof_n", 2)
                dmg = unarmed["damage"] if unarmed else str(max(1, 1 + mods["str"]))
                out.append({"sel": f"src-melee={mid}", "name": mname, "bonus": bonus, "dmg": dmg, "dtype": "дробящий", "melee": True,
                            "ranged": False, "magical": False, "crit_from": crit_from, "extra": "", "notes": [], "weapon": False,
                            "ability": (unarmed or {}).get("ability", "str"), "worn": worn})
        magic = companion_magic(akey) or form_magic(akey)
        for i, act in enumerate(opts.get("monster_actions") or [], 1):
            p = CR.parse_monster_attack(act.get("hint"))
            if p:
                out.append({"sel": f"src-monster={i}", "name": act["name"], "bonus": p["bonus"], "dmg": p["dmg"], "dtype": p["dtype"],
                            "melee": p["melee"], "ranged": p["ranged"] and not p["both"], "thrown": p["both"], "magical": magic,
                            "crit_from": opts["pal"]["crit"] if opts.get("pal") else 20, "reach": p["reach"], "range": p["range"],
                            "extra": " + ".join(f"{e['dice']} {e['dtype']}".strip() for e in p["extra"]),
                            "alt": " или ".join(e["dice"] for e in p["alt"]), "notes": [], "weapon": True})
        return out

    a.attack_sources = sources

    def spell_source(cid, akey, sid, slot="", way=""):
        """Заклинание с проверкой попадания («Огненный снаряд», «Наводящий снаряд») как источник атаки — тот же бросок, что у оружия:
        бонус и Сл того класса, от которого заклинание, кости с учётом ячейки и уровня. None — бить им нечем."""
        opts = a.actor_options(akey, cid)
        sp = next((x for x in opts.get("spells") or [] if x["id"] == sid), None)
        n = a.spell_numbers_cast(sid) if sp else None
        if not n or not n.get("atk") or (n.get("rays") or 0) > 1:
            return None
        sa = opts.get("spell_attack") or {}
        if opts.get("is_pc"):
            sa = hero_gifts.nums(opts["ch"]["calc"], sid, way or None, a.load_char_state(opts["ch"]["id"])) or sa
        lvl = int(slot) if str(slot).isdigit() else (opts.get("pact") or {}).get("level") if slot == "pact" else None
        if not slot:          # «Прикосновение вампира» на следующем ходу: без ячейки, но тем же кругом
            lvl = spell_adds.paid_level((a.subject_by_key(akey, cid, a.Snapshot()) or [{}])[0], sp) or None
        level = opts["ch"]["calc"]["level"] if opts.get("is_pc") else (opts.get("mon_spells") or {}).get("level") or 1
        dmg = _SN.dice_at(n, sp["level"], lvl, level)["dmg"]
        if opts.get("is_pc"):          # прибавки, которые окно считает само: «Могущественное колдовство» (turntables/spell_adds.py)
            adds = a.spell_adds(opts["ch"]["calc"], sp, n, a.load_char_state(opts["ch"]["id"]))
            dmg = CR.add_mod(dmg, sum(r.get("n", 0) + r.get("per", 0) * (lvl or sp["level"]) for r in adds if spell_adds.plain(r, n)))
        ab = next((x["id"] for x in a.dnd_data.ABILITIES if x["name"] == sa.get("ability")), "int")
        return {"sel": f"src-spell={sid}", "name": sp["name"], "bonus": CR.to_int(sa.get("attack"), 0), "dmg": dmg, "vers": "", "dtype": CR.DTYPE_RU.get(n.get("dt"), ""),
                "melee": n["atk"] == "melee", "ranged": n["atk"] == "ranged", "thrown": False, "magical": True, "heavy": False, "finesse": False, "light": False,
                "proficient": True, "ability": ab, "ammo": False, "silver": False, "extra": "", "notes": [], "weapon": False, "res": "", "item": None, "srd": "",
                "crit_from": 20, "spell": True, "cast": True, "lv": sp["level"], "charge": None, "worn": []}

    def field_pair(cid, akey, tkey):
        """Подсказки поля для пары, если обе фишки стоят на одном поле: {"ft", "hints", "cover"} или None."""
        fn = getattr(a, "vtt_pair_aim", None)
        if not fn:
            return None
        try:
            return fn(cid, akey, tkey)
        except Exception:         # поле — подсказка, а не условие: без него окно работает как обычно
            return None

    a.field_pair = field_pair

    def surprised(cid, key):
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if not cb or cb["round"] != 1:
            return False
        kind, _, ref = key.partition(":")
        col, k = ("id", "enemy") if kind == "en" else ("ref_id", kind)
        row = get_db().execute(f"SELECT extra FROM combatants WHERE combat_id = ? AND kind = ? AND {col} = ?", (cb["id"], k, ref)).fetchone()
        return bool(row and jload(row["extra"]).get("surprised"))

    def not_acted(cid, key):
        """Первый раунд, а очередь цели ещё не дошла."""
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if not cb or cb["round"] != 1:
            return False
        kind, _, ref = key.partition(":")
        order = a.combat_order(cb["id"])
        idx = next((i for i, r in enumerate(order) if (str(r["id"]) == ref if kind == "en" else r["kind"] == kind and str(r["ref_id"]) == ref)),
                   None)
        return idx is not None and idx > cb["turn"]

    def attack_setup(cid, akey, tkey, sel, thrown=False, slot="", way=""):
        att, tgt = creature(akey, cid), (a.break_creature if a.is_thing(tkey) else creature)(tkey, cid)          # цель — и предмет (breakables.py)
        if not att or not tgt:
            return None
        src = spell_source(cid, akey, sel[10:], slot, way) if sel.startswith("src-spell=") else next((s for s in sources(akey, cid) if s["sel"] == sel), None)
        if src is None:
            return None
        melee = src["melee"] and not (thrown and src.get("thrown"))
        ranged = src["ranged"] or bool(thrown and src.get("thrown"))
        field = field_pair(cid, akey, tkey)
        far = CR.field_reach(src, bool(thrown and src.get("thrown")), field["ft"], field.get("reach")) if field else {"note": "", "long": False, "ok": True}
        field = dict(field, long=far["long"]) if field else None
        calc = att.get("calc") or {}
        assassin = MC.sub_lv(calc, "rogue", "assassin", "Ликвидация") >= 3
        live = {t["key"]: True for t in CR.toggles_for(calc, dict(src, melee=melee, ranged=ranged), att["st"].get("toggles"))
                if t["on"] and t["ok"]} if att["kind"] == "pc" else {}       # тумблер действует, только если он есть у героя и подходит атаке
        reasons = CR.attack_reasons(att["conds"], att["st"]["exhaustion"], tgt["conds"], melee, ranged, att["marks"], tgt["marks"], tkey,
                                    field, live, surprised(cid, tkey) or (assassin and not_acted(cid, tkey)), assassin,
                                    src.get("ability") or ("dex" if ranged else "str"))
        reasons, freed = FH.reasons(calc, reasons) if att["kind"] == "pc" and ranged else (reasons, [])
        reasons += SM.target_reasons(tgt["marks"], akey)     # «Обет вражды»: ваши атаки по цели — с преимуществом
        reasons += [CR.R("own", "adv", src["adv"])] if src.get("adv") else []          # сама атака всегда с преимуществом: «Жуткие удары»
        auto, auto_why = CR.auto_crit(tgt["conds"], melee, (field or {}).get("ft"))
        if assassin and surprised(cid, tkey):
            auto, auto_why = True, "Убийство: попадание по застигнутому врасплох — критическое"
        cover = a.auras.rest_cover(cid, tkey, ((field or {}).get("cover") or {}).get("ac") or 0)
        src = dict(src, melee=melee, ranged=ranged)
        if att["kind"] == "pc" and any(m.get("sp") == "hexblade_curse" and m.get("src") == akey for m in tgt["marks"]):
            src["crit_from"] = min(src.get("crit_from") or 20, 19)      # Проклятие ведьмовского клинка: крит на 19–20
        if any(m.get("sp") == magic_items.FATE_CUT for m in tgt["marks"]):
            src["crit_from"] = min(src.get("crit_from") or 20, 19)      # нить судьбы перерезана: так бьёт любой
        if att["kind"] == "pc":                   # подсказка у оружия, ставшая добавкой «После попадания», в окне не повторяется
            hints = CR.hit_hints(calc)
            adv = FH.adv(calc, src.get("ability") or ("dex" if ranged else "str"))        # скажет у костей, когда есть преимущество
            src["notes"] = [n for n in src.get("notes") or [] if not any(h in n for h in hints) and not (adv and "Эльфийская точность" in n)] + freed
            src["feat_adv"] = adv
        if att["kind"] == "pc":                   # облик: «Священное оружие» +ХАР к попаданию, «Непобедимый покоритель» — крит с 19
            src = SM.stance_attack(calc, att["marks"], akey, src)
            src["crit_from"] = CR.crit_from(calc, src, {"toggles": live, "marks": att["marks"], "tmarks": tgt["marks"], "akey": akey, "race": foe_facts(tgt).get("race")})
        low = SM.crit_marks(tgt["marks"], akey)          # метка на цели: крит с 19 — всему отряду или тому, кто поставил
        if low:
            src["crit_from"] = min(src.get("crit_from") or 20, low)
        if att["kind"] == "pc":                   # тумблеры: «Мастер большого оружия», «Меткий стрелок», «Ярость»
            bonus, plus, tnotes = CR.apply_toggles(src, att["st"].get("toggles"), calc)
            src = dict(src, bonus=bonus, notes=list(src.get("notes") or []) + tnotes,
                       dmg=CR.add_mod(src["dmg"], plus), vers=CR.add_mod(src.get("vers") or "", plus))
            for why, n in M.plain_mods(att["marks"], "atk"):          # глазная гниль: −1 к атакам (turntables/diseases.py)
                src = dict(src, bonus=(src.get("bonus") or 0) + n, notes=list(src.get("notes") or []) + [f"{why}: {CR.fmt(n)} к атаке, уже в бонусе"])
        if not far["ok"]:          # поле видит, что цель дальше: бросать не запрещаем, но говорим
            src = dict(src, notes=[f"На поле {field['ft']} фт. до цели, {far['note']}"] + list(src.get("notes") or []))
        return {"att": att, "tgt": tgt, "src": src, "melee": melee, "ranged": ranged, "reasons": reasons, "auto": auto, "auto_why": auto_why,
                "field": field, "cover": cover if isinstance(cover, int) else 0}

    a.attack_setup = attack_setup

    def dmg_hint(src, crit, mode="dice"):
        """Подсказка урона. mode — как в кампании считается крит (turn_panel.CRIT_MODES)."""
        base = src["dmg"] or "—"
        extra = (" + " + src["extra"]) if src.get("extra") else ""
        dtype = f" {src['dtype']}" if src.get("dtype") else ""
        if not crit:
            alt = f" (или {src['alt']})" if src.get("alt") else ""      # второй вариант удара врага: двумя руками, в ярости, вблизи
            return f"Урон: {base}{dtype}{alt}{extra}" + (f" (двумя руками {src['vers']})" if src.get("vers") else "")
        if mode == "double":
            return dmg_hint(src, False) + ". Впишите обычный бросок, сайт удвоит итог."
        if mode == "max":
            return dmg_hint(src, False) + ". Впишите обычный бросок, максимум костей сайт прибавит сам."
        return (f"Удвойте кости: {base}{extra} → {CR.crit_dice(base)}{(' + ' + CR.crit_dice(src['extra'])) if src.get('extra') else ''}{dtype}; "
                "Скрытая атака, «Божественная кара» и другие кости урона тоже удваиваются, модификаторы — нет.")

    def crit_info(cid, src):
        """Окну урона: правило крита и максимум костей этой атаки (основной, дополнительный, двумя руками)."""
        return {"mode": a.combat_rules_of(cid)["crit"], "max": CR.crit_max(src.get("dmg")), "extra": CR.crit_max(src.get("extra")),
                "vers": CR.crit_max(src.get("vers"))}

    def attack_left(st, ctx, w):
        """Атака со своим счётчиком («Бросок камня»): сколько осталось и почему бить нельзя → (осталось, всего, "" или причина)."""
        r = next((x for x in st["resources"] if x.get("key") == w["res"]), None) or \
            next(({"cur": a.dnd_data.filled(p), "max": p[2], "reset": p[3]} for p in ctx.presets if p[0] == w["res"]), {"cur": 0, "max": 0, "reset": "long"})
        rest = "короткого или долгого отдыха" if r.get("reset") == "short" else "долгого отдыха"
        return r["cur"], r["max"], "" if r["cur"] > 0 else f"«{w['name']}»: больше нет, вернётся после {rest}."

    a.attack_left = attack_left

    def left_of(s):
        """То же для разобранной атаки; None — счётчика у неё нет."""
        return attack_left(s["att"]["st"], a.char_ctx(s["att"]["ch"]), s["src"]) if s["src"].get("res") and s["att"].get("ch") else None

    @app.route("/campaign/<int:cid>/attack/info")
    @a.login_required
    def attack_info(cid):
        """Окно броска атаки: бонус, подсказка урона и причины ▲/▼ (каждая — с галочкой). КД цели — только Мастеру."""
        c = a.get_campaign(cid)
        akey, tkey = request.args.get("actor", ""), request.args.get("target", "")
        if not a.can_act_key(akey, c):
            abort(403)
        s = attack_setup(cid, akey, tkey, request.args.get("src", ""), request.args.get("thrown") == "1", request.args.get("slot", ""), request.args.get("way", ""))
        if s is None:
            foe_own = not akey.startswith("pc:") and request.args.get("src", "").startswith(("src-spell=", "src-melee=", "src-monster="))
            if foe_own and creature(akey, cid) and creature(tkey, cid):          # у гоблина нет чисел для заклинания или удара кулаком
                return {"ok": False, "error": "Своих чисел для этой атаки в статблоке нет: отметьте, как вышло."}
            return {"ok": False, "error": "Выберите, чем атаковать и по кому."}, 400
        left = left_of(s)
        if left and left[2]:
            return {"ok": False, "error": left[2]}, 409
        s["reasons"] = a.mark_reasons(cid, akey, request.args.get("mh"), s["melee"]) + s["reasons"]       # «Пометка»: удар вслед
        out = {"ok": True, "bonus": s["src"]["bonus"], "bonus_txt": CR.fmt(s["src"]["bonus"]), "name": s["src"]["name"],
               "dmg": dmg_hint(s["src"], False), "dmg_crit": dmg_hint(s["src"], True, a.combat_rules_of(cid)["crit"]),
               "crit": crit_info(cid, s["src"]), "dtype": s["src"]["dtype"], "nums": action_win.numbers_of(s["src"]),
               "melee": s["melee"], "ranged": s["ranged"], "thrown_ok": bool(s["src"].get("thrown")),
               "reasons": s["reasons"], "auto": s["auto"], "auto_why": s["auto_why"], "crit_from": s["src"]["crit_from"],
               "target": s["tgt"]["name"], "notes": ([f"Осталось {left[0]} из {left[1]}"] if left else []) + (s["src"].get("notes") or []), "feat_adv": s["src"].get("feat_adv") or "",
               "toggles": CR.toggles_for(s["att"]["calc"], s["src"], s["att"]["st"].get("toggles")) if s["att"]["kind"] == "pc" and not s["src"].get("cast") else [],
               "attacks": {} if s["src"].get("cast") else attack_count(cid, akey, s["att"]), "mark": None if s["src"].get("cast") else a.mark_option(cid, akey, s["melee"]),
               "poison": a.poison_note(cid, akey, s["src"]["sel"])}        # яд на клинке: спросим после попадания
        # что даёт переключатель, написано на нём самом и под «?» — в пояснениях не повторяется
        names = [t["name"].split(" (")[0] for t in out["toggles"]]
        out["notes"] = [n for n in out["notes"] if not n.startswith("в ярости") and not any(x in n for x in names)]
        if a.is_admin():
            out["ac"] = s["tgt"]["ac"]
            out["cover"] = s["cover"]
        return out

    def public_name(cid, cr):
        """Имя участника так, как его видят игроки; у фишки, спрятанной на поле, имени для них нет."""
        db = get_db()
        kind, _, ref = cr["key"].partition(":")
        if kind in ("ob", "wl"):
            return a.break_public_name(cr["key"], cid)
        hid = a.hidden_combatants(cid)
        if hid:
            if kind == "en":
                cmb = int(ref)
            else:
                row = db.execute("SELECT m.id FROM combatants m JOIN combats c ON c.id = m.combat_id"
                                 " WHERE c.campaign_id = ? AND m.kind = ? AND m.ref_id = ?", (cid, kind, int(ref))).fetchone()
                cmb = row["id"] if row else None
            if cmb in hid:
                return ""
        if kind == "npc":
            row = db.execute("SELECT * FROM npcs WHERE id = ?", (int(ref),)).fetchone()
            return a.npc_display(row) if row else ""
        return cr["name"]

    a.combat_public_name = public_name

    def crit_scene(cid, s):
        """Сцена «Критическое попадание!» у всего стола и на телевизоре (static/fx-moments.js, crit-hit).
        Возвращает событие для страницы бросившего — у него сцена начинается сразу, без ожидания опроса.
        Тот же бросок, вписанный повторно в течение нескольких секунд, новую сцену не заводит."""
        db = get_db()
        data = {"who": public_name(cid, s["att"]), "target": public_name(cid, s["tgt"])}
        last = db.execute("SELECT id, data FROM fx_events WHERE campaign_id = ? AND kind = 'crit-hit'"
                          " AND created_at >= datetime('now', 'localtime', '-6 seconds') ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if last and jload(last["data"]) == data:
            fid = last["id"]
        else:
            a.fx_event(cid, "crit-hit", **data)
            fid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        return {"key": f"fx-{fid}", "kind": "crit-hit", "data": data}

    @app.route("/campaign/<int:cid>/attack/roll", methods=["POST"])
    @a.login_required
    def attack_roll(cid):
        """Игрок (или Мастер) вписал к20: сайт складывает с бонусом и сравнивает с КД цели."""
        c = a.get_campaign(cid)
        f = request.form
        akey, tkey = f.get("actor", ""), f.get("target", "")
        if not a.can_act_key(akey, c):
            abort(403)
        s = attack_setup(cid, akey, tkey, f.get("src", ""), f.get("thrown") == "1", f.get("slot", ""), f.get("way", ""))
        if s is None:
            return {"ok": False, "error": "Выберите, чем атаковать и по кому."}, 400
        left = left_of(s)
        if left and left[2]:
            return {"ok": False, "error": left[2]}, 409
        s["reasons"] = a.mark_reasons(cid, akey, f.get("mh"), s["melee"]) + s["reasons"]
        d1, d2 = CR.to_int(f.get("d1")), CR.to_int(f.get("d2"))
        if d1 is None or not 1 <= d1 <= 20 or (d2 is not None and not 1 <= d2 <= 20):
            return {"ok": False, "error": "Впишите, что выпало на к20 (от 1 до 20)."}, 400
        on = set(f.getlist("on")) if f.get("picked") == "1" else None
        mode, mode_text = CR.mode_of(s["reasons"], on)
        if f.get("fixed") == "1":            # «Знамение»: число заменило весь бросок, преимущество и помеха уже ни при чём
            mode, mode_text, d2 = "normal", "Знамение", None
        if mode != "normal" and d2 is None:
            return {"ok": False, "error": "Бросьте два к20: " + ("берётся больший." if mode == "adv" else "берётся меньший.")}, 400
        auto = s["auto"] and f.get("autocrit", "1") == "1"
        cover = CR.to_int(f.get("cover"), s["cover"]) if a.is_admin() else s["cover"]
        ac = s["tgt"]["ac"] + (cover or 0) if s["tgt"]["ac"] is not None else None
        bonus = s["src"]["bonus"] + CR.to_int(f.get("extra_bonus"), 0)
        r = CR.roll_attack(d1, d2, mode, bonus, ac, s["src"]["crit_from"], auto)
        if f.get("sure") == "1" and s["melee"] and akey.startswith("pc:") and any(d.get("hit") for d in (a.get_character(int(akey[3:]))["calc"].get("fx") or {}).get("own_die") or ()):
            r["hit"] = True                  # «Дар боевой удали»: рукопашный промах стал попаданием (turntables/boons.py)
        verdict = "критическое попадание!" if r["crit"] else "попадание" if r["hit"] else "промах"
        public = f"{s['tgt']['name']}: {verdict}" + (" (натуральная 1)" if r["nat1"] else "")
        gm_text = (f"🎯 {s['att']['name']} → {s['tgt']['name']} ({s['src']['name']}): к20 {r['dice']} {CR.fmt(bonus)} = {r['total']}"
                   + (f" против КД {ac}" + (f" (с укрытием +{cover})" if cover else "") if ac is not None else " (КД цели неизвестен)")
                   + f" — {verdict.rstrip('!')}" + (f"; {mode_text}" if mode_text else ""))
        db = get_db()
        data = {"d1": d1, "d2": d2, "mode": mode, "bonus": bonus, "total": r["total"], "ac": ac, "hit": r["hit"], "crit": r["crit"],
                "nat1": r["nat1"], "nat20": r["nat20"], "src": s["src"]["sel"], "name": s["src"]["name"], "melee": s["melee"], "ranged": s["ranged"],
                "dtype": s["src"]["dtype"], "dts": CR.types_all(f"{s['src']['dmg']} + {s['src']['dtype']}"), "crit_from": s["src"]["crit_from"], "auto": bool(auto),
                "reasons": [x["id"] for x in s["reasons"] if (x["on"] if on is None else x["id"] in on)], "at": time.time(), "by": akey}
        guard = next((m for m in s["att"]["marks"] or () if "half:others" in (m.get("rf") or "").split() and m.get("src") != tkey), None)
        if guard:                            # «Древние защитники»: у всех, кроме варвара, сопротивление урону этой атаки
            data["resist"] = sorted(CR.DTYPE_RU)
        calm = _TR.peace(cid, tkey, akey) if r["hit"] else None
        if calm:                             # «Эмиссар искупления»: урон вдвое меньше, половина прошедшего — обидчику
            data.update(resist=sorted(CR.DTYPE_RU), echo={"do": "mirror", "part": 1, "name": calm["name"], "dt": "излучение", "key": tkey})
        _TR.peace_break(cid, akey, [tkey])
        rid = db.execute("INSERT INTO attack_rolls (campaign_id, actor, target, data, created_at) VALUES (?, ?, ?, ?, ?)",
                         (cid, akey, tkey, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        a.log_event(cid, gm_text, kind="combat", gm_only=True)
        a.mark_strike(cid, akey, f.get("mh"))
        if f.get("mark") == "1":
            a.mark_from_roll(cid, akey, tkey, s["melee"])
        scene = crit_scene(cid, s) if r["crit"] else None
        if scene is None and r["nat1"] and s["att"]["kind"] == "pc":        # натуральная 1 героя: сцена у бросившего и на телевизоре
            tgt_name = public_name(cid, s["tgt"])
            scene = a.fx_natural(cid, 1, s["att"]["name"], "атака" + (f" → {tgt_name}" if tgt_name else ""))
        wait = None
        friend = a.reaction_ally(cid, tkey, akey) if r["hit"] else ""        # НПС отряда или спутник: вступиться могут герои
        if r["hit"] and (friend or tkey.startswith("pc:") and s["tgt"].get("owner") != a.current_user()["id"]):
            by = public_name(cid, s["att"]) or "Кто-то"
            rid_ask = a.reaction_ask(cid, tkey, rid, data, by)     # «Использовать реакцию?» у игрока цели
            asks = ([(rid_ask, s["tgt"]["name"])] if rid_ask else []) + \
                a.reaction_bend_asks(cid, tkey, rid, data, by, friend or s["tgt"]["name"])   # «Подчинение удачи» у чародеев
            if asks:             # Мастер ждёт всех сразу: /reaction/<id> первого окна отвечает за весь бросок
                wait = {"id": asks[0][0], "name": ", ".join(n for _, n in asks), "url": a.url_for("reaction_state", rid=asks[0][0]),
                        "skip": a.url_for("reaction_answer", rid=asks[0][0])}
        elif not r["hit"] and tkey.startswith("pc:"):
            a.reaction_miss_ask(cid, tkey, rid, data, public_name(cid, s["att"]) or "Кто-то")
        db.commit()
        if any(x["id"] == "reckless" for x in s["reasons"]) and (on is None or "reckless" in on):
            reckless(cid, akey, s["att"])          # «Безрассудная атака»: атаки по нему с преимуществом до его хода
            db.commit()
        out = {"ok": True, "id": rid, "hit": r["hit"], "crit": r["crit"], "nat1": r["nat1"], "nat20": r["nat20"], "text": public,
               "mode": mode, "mode_text": mode_text, "dmg": dmg_hint(s["src"], r["crit"], a.combat_rules_of(cid)["crit"]), "dtype": s["src"]["dtype"],
               "addons": addons(cid, akey, s, r["crit"], r["nat20"]) + a.poison_addon(cid, akey, s["src"]["sel"]) if r["hit"] else [], "wait": wait}
        if scene:
            out["fx"] = scene
        if a.is_admin():
            out["gm"] = gm_text[2:]
        return out

    # ---------------- тумблеры, «После попадания», несколько атак (1.27, 1.28, 1.17) ----------------
    def cb_row(cid, key):
        """(бой, строка участника) по ключу действующего (pc:1 / npc:2 / en:3); (None, None) — вне боя."""
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        kind, _, ref = key.partition(":")
        if not cb or not ref.isdigit():
            return None, None
        col, k = ("id", "enemy") if kind == "en" else ("ref_id", kind)
        return cb, db.execute(f"SELECT * FROM combatants WHERE combat_id = ? AND kind = ? AND {col} = ?", (cb["id"], k, int(ref))).fetchone()

    a.combat_row_of = cb_row

    def turn_key(cb):
        return f"{cb['round']}-{cb['turn']}"

    a.combat_turn_key = turn_key

    def reckless(cid, akey, att):
        cb, row = cb_row(cid, akey)
        until = {"who": f"cb:{row['id']}", "when": "start", "skip": 0} if row else None
        st = a.load_char_state(att["ch"]["id"])
        fresh = not any(m["k"] == "reckless" for m in st.get("marks") or [])
        M.add(st, "reckless", "Безрассудная атака: атаки по нему с преимуществом", src=akey, until=until, rounds=None if until else 1)
        if fresh:
            lines = []
            SM.together("reckless", att["calc"], st, a.char_ctx(att["ch"]), akey, lines, row["id"] if row else None)
            if lines:
                a.log_event(cid, lines, kind="combat")
        a.save_char_state(att["ch"]["id"], st)

    def attack_count(cid, akey, att):
        """{"n": сделано атак этим действием, "max": сколько даёт действие «Атака»}."""
        mx = CR.attacks_per_action(att["calc"]) if att.get("calc") else 1
        cb, row = cb_row(cid, akey)
        econ = jload(row["econ"]) if row else {}
        return {"n": econ.get("atk", 0), "max": mx}

    def addons(cid, akey, s, crit=False, nat20=False):
        att, tgt = s["att"], s["tgt"]
        if tgt.get("thing"):          # Скрытая атака, кара, метки — только по существам, а это предмет
            return []
        calc, st = AU.with_hits(att["ch"] if att["kind"] == "pc" else att.get("pal"), att["st"]), att["st"]
        cb, row = cb_row(cid, akey)
        econ = jload(row["econ"]) if row else {}
        used = {k for k, v in econ.items() if cb and v == turn_key(cb) and (k in ("sneak", "colossus") or k.startswith("fx:"))}
        if att["kind"] != "pc":          # спутник, НПС отряда, враг-нежить: своих строк нет, только аура героя рядом
            own = CR.data_addons(calc, s["src"], {}, (tgt.get("mon") or {}).get("type_key", ""), used, {})
            if att.get("sidekick"):      # «Скоординированный удар» — только по тому, против кого помогал
                own += SM.mark_hits([m for m in st.get("marks") or [] if m.get("vs") in (None, "", tgt["key"])], tgt.get("marks"), akey, s["src"], used)
            return own
        tv = a.tracker_view(att["ch"])
        slots = [x["level"] for x in tv["slots"] if x["max"] - x["used"] > 0]
        if tv.get("pact") and tv["pact"]["used"] < tv["pact"]["count"]:
            slots.append(tv["pact"]["level"])
        res = {r["key"]: r["cur"] for r in st["resources"] if r.get("key")}
        for p in a.dnd_data.resource_presets(att["ch"]["data"], calc):
            res.setdefault(p[0], a.dnd_data.filled(p))
        res.update((h["res"], a.hd_left(calc, st)) for h in CR.on_hit_specs(calc) if a.is_hd(h.get("res")))
        foe = foe_facts(tgt)
        out = CR.addons_for(calc, s["src"], (st.get("conc") or {}).get("spell", ""), slots, res,
                             (tgt.get("mon") or {}).get("type_key", ""), foe["hurt"], used,
                             ctx={"toggles": st.get("toggles") or {}, "marks": st.get("marks") or [], "tmarks": tgt.get("marks") or [],
                                  "akey": akey, "round": cb["round"] if cb else None, "surprised": surprised(cid, tgt["key"]), "crit": crit, "nat20": nat20, **foe,
                                  "hd": SM.hd_left(st, a.char_ctx(att["ch"])), "temp": st.get("temp") or 0, "half": SM.half_hp(st, a.char_ctx(att["ch"])),
                                  "spent": [k for k in ("bonus", "reaction") if cb and econ.get(k)], "tconds": [c["key"] for c in (tgt.get("st") or {}).get("conditions") or []],
                                  "moved": (int(econ.get("moved") or 0) + ((a.field_move(cid, akey) or {}).get("used", 0) if getattr(a, "field_move", None) else 0)) if cb else 0,
                                  "reacted": bool(econ.get("reaction") or M.no_reaction(st.get("marks")))})
        out += SM.mark_hits(st.get("marks"), tgt.get("marks"), akey, s["src"], used)          # от союзников: метка на герое или на цели
        if s["src"].get("cast"):          # к лучу заклинания подходит «Сглаз», но не удары оружием
            out = [x for x in out if x["ok"] and x["id"] not in ("sneak", "stun", "hm", "colossus", "maneuver") and not x["id"].startswith("smite")]
        return out

    def rage_on(cid, ch, akey, st, notes=None):
        """Герой впал в ярость: метка на 10 раундов и переключатель — по нему считаются урон и сопротивления. Один путь для
        переключателя в броске атаки и для умения «Ярость» в окне «Действие». Трату ярости списывает вызвавший.
        True — у Пути дикой магии открылось окно «Всплеск дикости»."""
        M.add(st, "rage", "Ярость: сопротивление дробящему, колющему, рубящему; преимущество на проверки и спасброски Силы",
              src=akey, rounds=10)
        st["toggles"]["rage"] = True
        SM.together("rage", ch["calc"], st, a.char_ctx(ch), akey, [] if notes is None else notes, (cb_row(cid, akey)[1] or {"id": None})["id"])
        return bool(a.barb_on_rage(cid, ch))

    a.rage_on = rage_on

    @app.route("/campaign/<int:cid>/toggle", methods=["POST"])
    @a.login_required
    def attack_toggle(cid):
        """Тумблер атаки героя: «Мастер большого оружия», «Меткий стрелок», «Безрассудная атака», «Ярость»."""
        c = a.get_campaign(cid)
        akey, key = request.form.get("actor", ""), request.form.get("key", "")
        if not akey.startswith("pc:") or not a.can_act_key(akey, c) or key not in ("gwm", "ss", "reckless", "rage"):
            abort(403)
        ch = a.get_character(int(akey[3:]))
        snap = a.Snapshot().char(ch["id"])
        st = a.load_char_state(ch["id"])
        on = request.form.get("on") == "1"
        lines = []
        if key == "rage" and on and not st["toggles"].get("rage"):
            ctx = a.char_ctx(ch)
            spent, err = a.spend_resource(st, ctx, "rage", 1)
            if err:
                return {"ok": False, "error": err}, 409
            cb, row = cb_row(cid, akey)
            if row:
                econ = jload(row["econ"])
                econ["bonus"] = True
                get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
            lines.append(f"{ch['name']}: впадает в ярость ({spent}), бонусным действием")
            if rage_on(cid, ch, akey, st, lines):        # Путь дикой магии: «Всплеск дикости» — окно игроку «бросьте к8»
                lines[0] += "; всплеск дикости — ждём к8"
        elif key == "rage" and not on and st["toggles"].get("rage"):
            st["marks"] = [m for m in st["marks"] if m["k"] != "rage"]
            a.barb_clear(st)                      # вместе с яростью кончается и всплеск дикости
            a.barb_cancel(ch["id"])
            lines.append(f"{ch['name']}: ярость окончена")
        if on:
            st["toggles"][key] = True
        else:
            st["toggles"].pop(key, None)
        a.save_char_state(ch["id"], st)
        if lines:
            a.log_event(cid, lines, kind="action", undo=snap.dump())
        else:
            a.bump(cid)
        get_db().commit()
        return {"ok": True, "on": on}

    ADDON_RES = {"stun": ("ki", 1), "maneuver": ("superiority", 1)}

    def charge_src(cid, akey, atk):
        """Оружие этого броска и его заряды сейчас: вещь могли изменить, пока окно было открыто."""
        src = next((s for s in sources(akey, cid) if s["sel"] == atk.get("src")), None)
        return dict(src, melee=bool(atk.get("melee"))) if src else {}

    def charge_ctx(cid, akey, atk, econ_slot=""):
        """Условия строк с зарядами на миг записи: крит, хиты цели, свободна ли реакция."""
        _, row = cb_row(cid, akey)
        return {"crit": atk.get("crit"), "nat20": atk.get("nat20"), **foe_facts(creature(atk.get("target") or "", cid)),
                "reacted": econ_slot == "reaction" or bool(row and jload(row["econ"]).get("reaction"))}

    def charge_problems(cid, akey, f):
        """До записи действия: зарядов в удар выбрано больше, чем осталось или разрешено."""
        asked = {}
        for i in f.getlist("addon"):
            if i.startswith("charge:"):
                ref, n = CR.charge_ref(i)
                asked[ref] = asked.get(ref, 0) + n
        shot = get_db().execute("SELECT data, target FROM attack_rolls WHERE id = ? AND campaign_id = ? AND actor = ?",
                                (CR.to_int(f.get("atk_id"), 0) or 0, cid, akey)).fetchone() if asked else None
        if shot is None or not jload(shot["data"]).get("hit"):
            return []                        # реакция цели превратила попадание в промах — заряды не тратятся
        atk = dict(jload(shot["data"]), target=shot["target"])
        src, ctx = charge_src(cid, akey, atk), charge_ctx(cid, akey, atk, f.get("econ"))
        return [why for why in (CR.charge_problem(src, n, ref, ctx) for ref, n in asked.items()) if why]

    a.charge_src, a.charge_problems = charge_src, charge_problems

    def reacted(row_id):
        """Свойство вещи заняло реакцию."""
        econ = jload(get_db().execute("SELECT econ FROM combatants WHERE id = ?", (row_id,)).fetchone()["econ"])
        get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(dict(econ, reaction=True)), row_id))

    def apply_addons(cid, akey, ids, a_st, a_ctx, opts, atk, spends, gm_notes, pub_notes, snap):
        """Записать «После попадания»: списать ресурс (ячейка кары, ци, кость превосходства, заряды оружия), отметить «раз в ход»,
        у «Ошеломляющего удара» — спасбросок цели после записи урона (stun_save). Возвращает список названий для лога."""
        target_key = atk["target"]
        if not opts.get("is_pc"):
            ids = [i for i in ids if i.startswith(("fx:aura", "mk:") if opts.get("pal") else "fx:aura")]
            if not ids:
                return []
        db = get_db()
        cb, row = cb_row(cid, akey)
        for on in ("crit", "nat20") if opts.get("is_pc") else ():                 # «Искусный стрелок»: выпавшая 20 возвращает счётчик
            if atk.get(on):
                src = next((s for s in sources(akey, cid) if s["sel"] == atk.get("src")), None)
                _TR.slain(opts["ch"]["calc"], a_st, a_ctx, [], gm_notes if akey.startswith("en:") else pub_notes, on=on, src=dict(src, melee=bool(atk.get("melee")), ranged=bool(atk.get("ranged"))) if src else None)
        if not ids:
            return []
        names = []
        calc = AU.with_hits(opts["ch"] if opts.get("is_pc") else AU.mate(cid, akey), a_st)
        for aid in ids[:6]:
            if aid.startswith("smite:") and aid[6:].isdigit():
                lvl = int(aid[6:])
                tv = a.tracker_view(opts["ch"], st=a_st)
                free = next((x for x in tv["slots"] if x["level"] == lvl and x["max"] > x["used"]), None)
                if free:
                    a_st["slots_used"][str(lvl)] = a_st["slots_used"].get(str(lvl), 0) + 1
                    spends.append(f"ячейка {lvl} круга")
                elif tv.get("pact") and tv["pact"]["level"] == lvl and tv["pact"]["used"] < tv["pact"]["count"]:
                    a_st["pact_used"] += 1
                    spends.append(f"ячейка договора ({lvl} круг)")
                else:
                    gm_notes.append(f"{a_ctx.name}: «Божественная кара» {lvl} круга: свободной ячейки нет, проверьте.")
                    continue
                names.append(f"Божественная кара ({lvl} круг)")
            elif aid in ADDON_RES:
                key, n = ADDON_RES[aid]
                if aid == "stun":
                    n = MC.num(calc, "monk", "Ошеломляющий удар", "cost")
                spent, err = a.spend_resource(a_st, a_ctx, key, n) if n else ("", "")
                if err:
                    gm_notes.append(f"{a_ctx.name}: {err}")
                    continue
                if n:
                    spends.append(spent)
                names.append({"stun": "Ошеломляющий удар", "maneuver": "Приём мастера боевых искусств"}[aid])
                if aid == "stun" and target_key:      # спасбросок цели: окно — после записи урона (hit_saves)
                    opts.setdefault("hit_saves", []).append(stun_save(calc))
            elif aid.startswith("fx:"):           # добавка из данных умения
                full, (aid, count) = aid, CR.fx_ref(aid)          # «fx:ключ:3» — круг ячейки или сколько костей
                spec = next((h for h in CR.on_hit_specs(calc) if "fx:" + h["key"] == aid), None)
                if spec is None:
                    continue
                race = foe_facts(creature(target_key, cid)).get("race") if spec.get("vs") and target_key else None
                if race and race not in spec["vs"]:
                    gm_notes.append(f"{a_ctx.name}: «{spec['name']}» действует только {CR.against(spec['vs'])} — не засчитан.")
                    continue
                spec = dict(spec, aid=full) if full != aid else spec
                if spec.get("sneak") and "sneak" not in ids:
                    gm_notes.append(f"{a_ctx.name}: «{spec['name']}» отнимает кости «Скрытой атаки», а её в этом ударе нет — не засчитано.")
                    continue
                if spec.get("with_sneak") and "sneak" not in ids:
                    gm_notes.append(f"{a_ctx.name}: «{spec['name']}» — только вместе со «Скрытой атакой», не засчитано.")
                    continue
                per_turn = spec.get("per", "turn") == "turn"
                once = "fx:g:" + spec["group"] if spec.get("group") else aid
                econ = jload(db.execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"]) if row and cb else {}
                if per_turn and cb and econ.get(once) == turn_key(cb):
                    gm_notes.append(f"{a_ctx.name}: «{spec['name']}» уже был в этот ход — не засчитан.")
                    continue
                many = spec.get("n", 1) * (max(1, min(int(spec["up"]), count)) if spec.get("up") else 1)
                by_plus = bool(spec.get("slot_plus") and count)
                if spec.get("by_slot") or by_plus:          # платят ячейкой этого круга
                    spent = SM.spend_slot(a_st, a_ctx, count, exact=True)
                    if not spent:
                        gm_notes.append(f"{a_ctx.name}: «{spec['name']}» — " + f"свободной ячейки {count} круга нет, не засчитано.")
                        continue
                    spends.append(spent)
                elif spec.get("pay") == "temp":
                    if a_st["temp"] < many:
                        gm_notes.append(f"{a_ctx.name}: «{spec['name']}» — нет столько временных хитов, не засчитано.")
                        continue
                    a_st["temp"] -= many
                    spends.append(f"временные хиты −{many}")
                if spec.get("res") and not by_plus:
                    spent, err = a.spend_resource(a_st, a_ctx, spec["res"], many)
                    if err:
                        gm_notes.append(f"{a_ctx.name}: {spec['name']} — {err}")
                        continue
                    spends.append(spent)
                if spec.get("secret"):          # «Аура ненависти» на враге: игрокам не говорим, что он нежить
                    gm_notes.append(f"{a_ctx.name}: +{spec['dice']} к урону — {spec['name']}")
                else:
                    names.append(spec["name"])
                if spec.get("econ") and row and cb:          # добавка занимает бонусное действие или реакцию
                    econ[spec["econ"]] = True
                    db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
                if spec.get("self_dmg"):
                    a.tracker.apply(a_st, a_ctx, a._OpForm(op="damage", n=int(spec["self_dmg"])), pub_notes)
                if spec.get("temp"):          # попадание даёт временные хиты самому герою
                    a.tracker.apply(a_st, a_ctx, a._OpForm(op="temp", n=int(spec["temp"])), pub_notes)
                if spec.get("back"):
                    SM.give_back(spec["back"], a_st, a_ctx, {}, pub_notes, akey)
                stance = next((x for x in SM.specs(calc, ("stance",)) if x["key"] == spec["stance"]), None) if spec.get("stance") else None
                if stance:                    # попадание прикрывает самого героя: «Могущественный рой»
                    SM.apply(stance, None, {}, a_st, a_ctx, akey, pub_notes, row["id"] if row else None)
                if spec.get("burn"):          # яд на оружии действует один раз — своя метка снята
                    a_st["marks"] = [m for m in a_st.get("marks") or [] if m.get("sp") != spec["key"]]
                if spec.get("save") and target_key:          # спасбросок цели: окно — после записи урона (hit_saves)
                    opts.setdefault("hit_saves", []).append(spec)
                if spec.get("heal"):
                    opts.setdefault("hit_heal", []).append((full, spec))
                if spec.get("drain"):         # лечение на урон всего удара, а не одной добавки: 1 — весь, 0.5 — половина
                    opts.setdefault("drain", []).append((spec["name"], float(spec["drain"])))
                if spec.get("tmark") and target_key:
                    hit_mark(cid, target_key, spec, akey, a_ctx.name, row)
                if spec.get("cond") and target_key:          # состояние без спасброска: «Токсичное ремесло»
                    subj = a.subject_by_key(target_key, cid, a.Snapshot())
                    if subj:
                        till = {"who": f"cb:{row['id']}", "when": "end", "skip": 1 if SM.turn_now(cid) == row["id"] else 0, "label": f"до конца следующего хода: {a_ctx.name}"} if row else None
                        a.tracker.add_condition(subj[0], subj[1], spec["cond"], spec.get("rounds") or (None if till else 1), None if spec.get("rounds") else till, pub_notes)
                        subj[2]()
                if spec.get("reveal") and target_key:          # узнали защиты цели: памятка самому герою, до отдыха
                    a_st["marks"] = [m for m in a_st.get("marks") or [] if not (m.get("sp") == "reveal" and m.get("vs") == target_key)]
                    M.add(a_st, "other", f"{public_name(cid, creature(target_key, cid))}: {SM.reveal(cid, target_key)}", sp="reveal", src=akey, vs=target_key, same=False)
                if per_turn and row and cb:
                    econ[once] = turn_key(cb)
                    db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
            elif aid.startswith("mk:"):  # добавка от союзника: метка на герое или на цели
                name = SM.mark_hit_done(a_st, aid, target_key, cid)
                if not name:
                    continue
                names.append(name)
                if row and cb:
                    econ = jload(db.execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"])
                    econ["fx:" + aid] = turn_key(cb)
                    db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
            elif aid.startswith("charge:"):       # заряды оружия (посох ударов) или вещи на герое (пальто): сколько — проверил charge_problems
                src, (ref, n) = charge_src(cid, akey, atk), CR.charge_ref(aid)
                if CR.charge_problem(src, n, ref, charge_ctx(cid, akey, atk)):
                    continue
                hit = CR.charge_of(src, ref)
                item = db.execute("SELECT * FROM items WHERE id = ?", (hit.get("item") or src["item"],)).fetchone()
                if hit.get("day"):
                    a.item_day_mark(item, hit["k"], True, snap)
                elif hit.get("pay") == "hd":
                    spends.append(f"Кость Хитов 1к{a.hit_die_spend(opts['ch'], a_st, int(hit['dice'][2:]))}")
                elif not any(hit.get(x) for x in ("free", "late", "per", "all")):
                    spends.append(a.item_spend_charges(item, n, pub_notes, snap))
                names.append(hit["name"])
                if hit.get("save") and target_key:       # посох увядания: спасбросок цели после урона
                    opts.setdefault("hit_saves", []).append(dict(hit, item=item["id"], aid=aid))
                if hit.get("heal"):
                    opts.setdefault("hit_heal", []).append((aid, hit))
                if hit.get("tmark") and target_key:
                    hit_mark(cid, target_key, hit, akey, a_ctx.name, row)
                if hit.get("react") and not hit.get("all") and row and cb:
                    reacted(row["id"])
            elif aid in ("sneak", "colossus", "hm", "hex"):
                names.append({"sneak": "Скрытая атака", "colossus": "Убийца колоссов", "hm": "Метка охотника", "hex": "Сглаз"}[aid])
                if aid in ("sneak", "colossus") and row and cb:
                    econ = jload(db.execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"])
                    econ[aid] = turn_key(cb)
                    db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        return names

    a.apply_addons = apply_addons

    def hit_saves(cid, akey, a_pub, f, opts, tkey, a_cb, cur_cb, magical, snap=None):
        """Добавки со спасброском («Удар великанов», «Отравитель»): просьба о спасброске цели — та же, что у заклинаний по
        области (turntables/group_saves.py). При провале — состояние, метка или урон самой добавки. → строки для лога."""
        out = []
        subj = a.subject_by_key(tkey, cid, a.Snapshot())
        if not subj or a.tracker.current_hp(subj[0], subj[1]) == 0:
            return [f"{h['name']}: не понадобилось" for h in opts.get("hit_saves") or [] if h.get("all")]          # уже повержена: спасаться некому
        for h in opts.get("hit_saves") or []:
            s = h["save"]
            title = s.get("title") or h["name"]
            if h.get("all"):                 # пять душ и реакция уходят только теперь: цель пережила сам удар
                if a_cb:
                    reacted(a_cb)
                out.append(a.item_spend_charges(get_db().execute("SELECT * FROM items WHERE id = ?", (h["item"],)).fetchone(), h["all"], out, snap))
            if s.get("below") and a.tracker.current_hp(subj[0], subj[1]) >= s["below"]:
                if h.get("all"):
                    out.append(f"{h['name']}: цель слишком крепка")
                continue
            till = s.get("until")
            until = {"who": f"cb:{a_cb}", "when": till, "skip": 1 if till == "end" and a_cb == cur_cb else 0,
                     "label": f"до {'начала' if till == 'start' else 'конца'} след. хода: {a_pub}"} if till and a_cb else None
            if till == "own":                # «до конца её следующего хода» — хода самой цели
                until = {"who": f"cb:{subj[5]}", "when": "end", "skip": 1 if subj[5] == cur_cb else 0, "label": "до конца своего след. хода"} if subj[5] else None
            rounds = s.get("rounds") or (1 if till and not until else None)
            again = {"ab": s["ab"], "dc": int(s["dc"]), "when": "end"} if s.get("again") else None          # снимается спасброском в конце ходов
            n = max(0, min(999, CR.to_int(f.get("sv_" + (h.get("aid") or "fx:" + h["key"])), 0) or 0)) if s.get("gate") else 0
            dt = CR.dtype_id(h.get("dt") or "") or ""
            mark = dict(s["tmark"], k="other", sp=h["key"], src=akey, src_name=a_pub, **({"until": until} if until else {"rounds": s["tmark"].get("rounds") or 1})) if s.get("tmark") else None
            slay = {"why": s["slay"], "dt": s.get("dt", ""), "item": h["item"] if h.get("late") else None} if s.get("slay") else None
            if slay and s.get("dread") and not foe_facts(creature(tkey, cid)).get("fearless"):          # булава распада: выстоял — испуган
                slay["dread"] = {"rounds": rounds, "until": until}
            _, text = a.group_save_create(cid, akey, a_pub, title + (f" (провал — {s['fail']}{', успех — испуг' if (slay or {}).get('dread') else ''})" if s.get("fail") else ""), s["ab"], int(s["dc"]), False,
                                          opts.get("struck") or [] if s.get("twice") else [{"n": n, "dt": dt}] if n else [], h.get("dt", "") if n else "", s.get("cond", ""), [tkey], magical,
                                          spell=bool(h.get("item")),          # свойство вещи — магия: «Сопротивление магии» помогает и от него
                                          cond_opt=(rounds, until, again), mark=mark, slay=slay, leech=bool(s.get("leech")), worse=s.get("worse"))
            out.append(f"{title}: {text}")
        return out

    a.hit_saves = hit_saves

    def hit_heal(cid, f, opts, tkey, magical, st, ctx, notes):
        """«Хватка алчности», «Кровавая ярость»: атакующий лечится на урон, который цель получила от этой добавки. → сделано ли."""
        done, crit = False, a.combat_rules_of(cid)["crit"] if f.get("crit") else "dice"
        for aid, h in opts.get("hit_heal") or []:
            n = max(0, min(999, CR.to_int(f.get("back_" + aid), 0) or 0))
            if not n:
                continue
            n = CR.crit_total(n, crit, CR.crit_max(str(h.get("dice") or "")))          # «максимум + бросок» и «вдвое» считает сайт — как и сам урон
            dt = CR.dtype_id(h.get("dt") or "") or ""
            d = target_damage(cid, tkey, [{"n": n, "dt": dt, "dts": [dt] if dt else [], "ru": h.get("dt", "")}], magical)
            n = (d["total"] if d else n) // (2 if h.get("heal") == "half" else 1)          # половина урона — «Сердце» дикой карты
            if n:
                a.tracker.apply(st, ctx, a._OpForm(op="heal", n=n), notes)
                done = True
        return done

    a.hit_heal = hit_heal

    def hit_mark(cid, tkey, spec, akey, a_name, row):
        """Метка добавки на цели до начала следующего хода атакующего («Рубака»: скорость −10 фт., «Крушитель»: атаки с преимуществом);
        until у метки: end — до конца его следующего хода, "" — без срока."""
        subj = a.subject_by_key(tkey, cid, a.Snapshot())
        if not subj:
            return
        t_st, t_save = subj[0], subj[2]
        kw = SM.stacked(t_st, dict(spec["tmark"]), spec["key"], akey)
        t_st["marks"] = [m for m in t_st.get("marks") or [] if not (m.get("sp") == spec["key"] and m.get("src") == akey)]
        if kw.pop("single", None):
            SM.single(spec["key"], akey, tkey)
        if any(kw.get(k) for k in ("hit", "hurt", "crit_on", "cimm")):          # что метка даёт отряду: крит с 19 по цели, добавка к урону
            kw["rf"] = SM.rf_of(spec["tmark"])
        extra = {k: kw.pop(k) for k in list(kw) if k in SM.TM_DATA}
        when = kw.pop("until", "start")
        skip = 1 if when == "end" and row and SM.turn_now(cid) == row["id"] else 0          # сейчас ещё этот ход, а нужен конец следующего
        M.add(t_st, "other", kw.pop("t"), sp=spec["key"], src=akey, src_name=a_name, same=False, rounds=kw.pop("rounds", None) or (None if row or not when else 1),
              until={"who": f"cb:{row['id']}", "when": when, "skip": skip} if row and when else None, **kw)
        for ids, more in ((extra.get("resist"), {}), (extra.get("weak"), {"vul": 1, "uses": 1 if spec["tmark"].get("once") else None})):
            if ids:
                M.add(t_st, "resist", spec["name"], dt=ids, sp=spec["key"], src=akey, same=False, rounds=None if row or not when else 1,
                      until={"who": f"cb:{row['id']}", "when": when, "skip": skip} if row and when else None, **more)
        t_save()

    def stun_save(calc):
        """«Ошеломляющий удар»: цель бросает спасбросок Телосложения и ошеломлена только при провале — до конца следующего
        хода монаха. До броска состояние не вешается: оно оборвало бы концентрацию цели, даже если та устоит."""
        mods = {x["id"]: a.dnd_data.mod(x["score"]) for x in calc["abilities"]}
        return {"name": "Ошеломляющий удар", "key": "stun",
                "save": {"ab": "con", "dc": 8 + calc.get("prof_n", 2) + mods["wis"], "cond": "stunned", "until": "end", "fail": "ошеломлён"}}

    def chain_attack(cid, akey, econ_slot, opts):
        """Действие «Атака» с несколькими атаками: (сделано, сколько всего) после записи этой атаки или None."""
        if econ_slot not in ("action", "attack") or not (opts.get("is_pc") or opts.get("pal")):
            return None
        cb, row = cb_row(cid, akey)
        if not row:
            return None
        econ = jload(get_db().execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"])
        econ["atk"] = (econ.get("atk", 0) if econ_slot == "attack" else 0) + 1
        get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        return econ["atk"], opts["pal"]["n_atk"] if opts.get("pal") else CR.attacks_per_action(opts["ch"]["calc"])

    a.chain_attack = chain_attack

    from turntables import roll_extras       # добавки к броску: «Везунчик», чужие кубики
    roll_extras.install(a)
    from turntables import portents          # «Знамение»: число прорицателя вместо к20
    portents.install(a)
    FH.install(a)
    from turntables import spell_numbers     # числа у заклинаний: /spells/numbers, /spell/<id>/numbers
    spell_numbers.install(a)
    from turntables import feat_dice         # кости хитов в чертах: «Дварфийская стойкость», «Искажённая метка», еда повара
    feat_dice.install(a)
    from turntables import metamagic         # метамагия в окне заклинания: чародей и «Адепт метамагии»
    metamagic.install(a)
    _GS.install(a)                           # спасброски по области: /gsave/<id>/roll, /gsave/<id>/gm
    from turntables import common_actions    # общие действия: Уклонение, Помощь, Подготовка, Захват, Толчок…
    common_actions.install(a)
    from turntables import disarm            # «Выбить оружие» и «На земле» (по настройке кампании)
    disarm.install(a)
    from turntables import stunts            # манёвры Руководства Мастера: сквозь врага, толчок вбок, взобраться (по настройке кампании)
    stunts.install(a)
    from turntables import turn_panel        # панель «Мой ход», движение, «Закончить ход», общий ход героев
    turn_panel.install(a)
    _RA.install(a)                           # просьба о реакции: «Щит», «Невероятное уклонение», «Контрзаклинание?»
    _MP.install(a)                           # монстры и опыт: ЛД/ЛС, внезапность, логово, «Раздать опыт»
    from turntables import mob_attack        # атаки толпы (Руководство Мастера): «нужно 14 → по 3 на попадание → 2 из 6»
    mob_attack.install(a)
    from turntables import cleave            # «Рассечение»: остаток урона — другому существу рядом
    cleave.install(a)
    from turntables import wounds            # «Массивный урон»: спасбросок Телосложения Сл 15 и таблица к10
    wounds.install(a)
    from turntables import marking           # «Пометка»: удар вслед уходящему, без траты реакции
    marking.install(a)
    _RS.install(a)                           # отдых с выбором, «Источник магии», волна дикой магии
    _IP.install(a)                           # предметы: заряды, неопознанные и проклятые, боеприпасы, свет
    _PC.install(a)                           # погоня без поля: дорожка на «Отряде» и телевизоре
    _EX.install(a)                           # исследование: «Скрытое в сцене», групповые проверки, «Тело», отношения НПС
    app.jinja_env.globals["chase_heroes"] = lambda cid: [ch for ch in a.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]
    from turntables import shapes            # «Дикий облик» и «Превращение»
    shapes.install(a)
    _AF.install(a)                           # «Недуги»: карточки героя и подсказки Мастеру
    _CS.install(a)                           # «Контрзаклинание» отменяет последнее чужое заклинание
    _PS.install(a)                           # яды: клинок, укус, спасбросок, «можно добыть яд»
    from turntables import item_powers       # магические вещи после удара: урон от цепа в начале хода
    item_powers.install(a)
    from turntables import fear              # «Страх» в окне «Мастер просит бросок»
    fear.install(a)
    from turntables import companions_combat  # спутники и призванные существа в бою, скакун
    companions_combat.install(a)
    from turntables import rule_warnings     # предупреждения по правилам: бонусное заклинание, компоненты, «не складывается»…
    rule_warnings.install(a)
    app.jinja_env.globals["unproficient_armor"] = lambda ch: rule_warnings.unproficient_armor(a.load_items(ch["id"]), ch["calc"])
    from turntables import injuries          # «Длительные травмы»: к20 по таблице, рана в листе, лечение
    injuries.install(a)
    from turntables import afflictions_win   # окно «Недуги»: кто чем болен, «Вылечить», «Раскрыть», тайный спасбросок
    afflictions_win.install(a)
    from turntables import cures, diseases          # болезни: заражение, симптомы, спасбросок по утрам
    diseases.install(a)
    cures.install(a)
    from turntables import poison_items, poison_secret          # тайные яды; противоядие, набор отравителя, «Подсыпать»
    poison_items.install(a)
    poison_secret.install(a)
    from turntables import madness, madness_win          # безумие: «Свести с ума», окно к100 у игрока, «Ужас»
    madness.install(a)
    madness_win.install(a)
    from turntables import lycanthropy, moon             # ликантропия и луна кампании — последними из «Недугов»
    moon.install(a)
    lycanthropy.install(a)

    def take_roll(cid, rid, akey):
        """Бросок атаки для записи действия (один раз) или None."""
        db = get_db()
        row = db.execute("SELECT * FROM attack_rolls WHERE id = ? AND campaign_id = ? AND actor = ? AND used = 0", (rid, cid, akey)).fetchone()
        if not row:
            return None
        d = jload(row["data"])
        if time.time() - d.get("at", 0) > ROLL_TTL:
            return None
        db.execute("UPDATE attack_rolls SET used = 1 WHERE id = ?", (row["id"],))
        a.reaction_roll_taken(cid, row["id"])          # кто не успел ответить «Использовать реакцию?», уже не ответит
        db.execute("DELETE FROM attack_rolls WHERE campaign_id = ? AND created_at < datetime('now', 'localtime', '-1 day')", (cid,))
        d["target"] = row["target"]
        return d

    a.take_attack_roll = take_roll

    @app.route("/campaign/<int:cid>/attack/<int:rid>/redo", methods=["POST"])
    @a.login_required
    def attack_redo(cid, rid):
        """Реакция цели потребовала второй к20: «Защищающая вспышка» — помеха, берётся меньший;
        «Рунический щит», «Хроно-сдвиг» — переброс, берётся новый. Вписывает тот, кто бросал атаку."""
        db = get_db()
        row = db.execute("SELECT * FROM attack_rolls WHERE id = ? AND campaign_id = ? AND used = 0", (rid, cid)).fetchone()
        if row is None:
            abort(404)
        actor = a.combat_creature(row["actor"], cid)
        if not (a.is_admin() or actor and actor.get("owner") == a.current_user()["id"]):
            abort(403)
        d = jload(row["data"])
        if not d.get("redo") or d.get("redo_done"):
            return {"ok": False, "error": "Второй к20 здесь не нужен."}, 409
        n = CR.to_int(request.form.get("d"), 0)
        if not 1 <= n <= 20:
            return {"ok": False, "error": "Впишите, что выпало на к20."}, 400
        was = d["d1"] if d["mode"] == "normal" or d.get("d2") is None else (max(d["d1"], d["d2"]) if d["mode"] == "adv" else min(d["d1"], d["d2"]))
        if d["redo"] == "dis":       # помеха: при преимуществе они гасят друг друга — берётся первый к20
            take = d["d1"] if d["mode"] == "adv" else min(was, n)
        else:
            take = n
        r = CR.roll_attack(take, None, "normal", d.get("bonus") or 0, d.get("ac"), d.get("crit_from") or 20, d.get("auto"))
        d.update(total=r["total"], hit=r["hit"], crit=r["crit"], nat1=r["nat1"], nat20=r["nat20"], redo_done=True, redo_d=n)
        db.execute("UPDATE attack_rolls SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), rid))
        verdict = "критическое попадание" if r["crit"] else "попадание" if r["hit"] else "промах"
        a.log_event(cid, f"🎯 второй к20 {n} → берётся {take}: {r['total']}" + (f" против КД {d['ac']}" if d.get("ac") is not None else "")
                    + f" — {verdict}", kind="combat", gm_only=True)
        db.commit()
        return {"ok": True, "hit": r["hit"], "crit": r["crit"], "take": take, "total": r["total"], "text": verdict}

    def use_help_marks(st, reason_ids):
        """Помощь даёт преимущество на первую атаку: использованная метка снимается."""
        for rid in reason_ids or []:
            if rid.startswith("help-"):
                M.remove(st, rid[5:])

    a.use_help_marks = use_help_marks

    # ---------------- урон из нескольких видов и защиты цели (1.10) ----------------
    def crit_maxes(f):
        """Максимум костей из формы: у основного урона и у каждой строки «+ ещё вид» (для крита «максимум + бросок»)."""
        return [max(0, min(999, CR.to_int(v, 0) or 0)) for v in [f.get("crit_max")] + f.getlist("part_cm")]

    a.crit_maxes = crit_maxes

    def damage_parts(f, amount, crit="dice"):
        """Части урона из формы: общее «Сколько» с видом и строки «+ ещё вид» → [{"n", "dt", "dts", "ru"}].
        crit — правило критического удара, если это крит: «max» и «double» сайт считает сам, для «dice» числа готовые."""
        rows = [(amount if f.get("amount") not in (None, "") else "", f.get("dtype", ""))] + list(zip(f.getlist("part_n"), f.getlist("part_dt")))
        maxes = crit_maxes(f)
        out = []
        for i, (n, dt) in enumerate(rows):
            given = str(n).strip() != ""
            n = max(0, CR.to_int(n, 0) or 0)
            if given:
                n = CR.crit_total(n, crit, maxes[i] if i < len(maxes) else 0)
            ids = CR.types_all(dt)
            if n or (dt or "").strip():
                out.append({"n": n, "dt": ids[0] if ids else "", "dts": ids, "ru": " ".join((dt or "").split())[:30]})
        out = [p for p in out if p["n"]]
        akey, cid = f.get("actor", ""), (request.view_args or {}).get("cid")
        if out and cid and akey.startswith("pc:"):          # «Ловкий выстрел», «Пламя искупления»: сопротивление не помеха
            me = creature(akey, cid)
            if me and (me["calc"].get("fx") or {}).get("pierce"):
                src = next((s for s in sources(akey, cid) if s["sel"] == f.get("src_sel")), None)
                ctx = {"marks": me["marks"], "akey": akey, "toggles": me["st"].get("toggles"), "ids": [CR.fx_ref(i)[0] for x in f.getlist("addon") for i in x.split(",")]}
                out = [dict(p, thru=CR.through(me["calc"], f.get("type", ""), src, ctx, p["dts"])) for p in out]
        return out

    a.damage_parts = damage_parts

    def source_magical(akey, cid, src_sel, kind):
        """Магический ли урон (для «немагических атак» в защитах цели): заклинания и умения — да, оружие — по отметке
        «магическое» у предмета, приёмы и действия существ — нет."""
        if kind in ("spell", "feature"):
            return True
        if src_sel.startswith("src-weapon="):
            ref = src_sel.split("=", 1)[1]
            if ref.isdigit():
                row = get_db().execute("SELECT data FROM items WHERE id = ?", (int(ref),)).fetchone()
                d = jload(row["data"]) if row else {}
                return bool(d.get("magic") or any(t.get("mag") for t in DT.active(d)))          # магическим его сделало умение: «Благословение кузницы»
        if src_sel.startswith("src-monster="):
            return companion_magic(akey) or form_magic(akey)
        return src_sel.startswith("src-item=")

    a.source_magical = source_magical

    def target_damage(cid, tkey, parts, magical, halve=False, extra=(), spell=False):
        """Расчёт урона по цели с её сопротивлениями, уязвимостями и иммунитетами:
        {"total", "text", "mod" (r/v/i для анимации), "changed", "warn"} или None, если цель неизвестна.
        extra — виды урона, к которым на этот раз есть сопротивление (реакция цели); spell — урон заклинания («Аура опеки»)."""
        c = (a.break_creature if a.is_thing(tkey) else creature)(tkey, cid)
        if c is None:
            return None
        defs, warn = c["defenses"], ""
        if spell and defs.get("spell"):
            extra = set(extra) | set(CR.DTYPE_RU)
        if extra:
            defs = dict(defs, res=dict(defs["res"], all=defs["res"]["all"] | set(extra)))
        rows = []
        for p in parts:
            rows.append({"n": p["n"], "dt": p["dt"], "thru": p.get("thru")})
            if len(p["dts"]) > 1:
                mods = {CR.apply_damage([{"n": 2, "dt": t}], defs, magical)["rows"][0]["mod"] for t in p["dts"]}
                if len(mods) > 1:
                    warn = f"у цели разная защита от «{p['ru']}»: разделите урон по видам («+ ещё вид»)"
        for who, kinds, ft in defs.get("maybe") or ():          # аура союзника, а расстояния до него сайт не знает
            if spell and "spell" in kinds and not defs.get("spell") or any(set(p["dts"]) & (kinds - defs["res"]["all"]) for p in parts):
                warn = "; ".join(x for x in (warn, f"«{who}»: сопротивление, если цель не дальше {ft} фт.") if x)
        r = CR.apply_damage(rows, defs, magical, halve=halve)
        changed = any(x["mod"] for x in r["rows"])
        return {"total": r["total"], "text": f"{c['name']}: {r['text']}", "mod": CR.hit_mod_of(r["rows"]), "changed": changed, "warn": warn,
                "rows": r["rows"]}

    a.target_damage = target_damage

    def one_add(cid, f, parts, spell_id="", lvl=None):
        """«Сияющая душа» и другие прибавки одной из целей заклинания: (ключ цели, части урона) — turntables/spell_adds.py."""
        akey, sid = f.get("actor", ""), spell_id or (f.get("src_sel") or "").partition("src-spell=")[2]
        sp = a.dnd_data.SPELLS_BY_ID.get(sid)
        ch = a.get_character(int(akey[3:])) if sp and akey.startswith("pc:") and akey[3:].isdigit() else None
        if not ch or not (ch["calc"].get("fx") or {}).get("spell_add"):
            return "", []
        st = a.load_char_state(ch["id"])
        lvl = lvl or CR.to_int(f.get("slot"), 0) or spell_adds.paid_level(st, sp) or sp["level"]
        return spell_adds.one_target(ch["calc"], sp, a.spell_numbers_cast(sid), st, f, lvl, parts)

    a.spell_one_add = one_add

    @app.route("/campaign/<int:cid>/damage/preview", methods=["POST"])
    @a.admin_required
    def damage_preview(cid):
        """Мастеру в «⚡ Действии»: расчёт урона по каждой отмеченной цели (сопротивления — из бестиария, расы, «Ярости»)."""
        a.get_campaign(cid)
        f = request.form
        try:
            amount = int(f.get("amount") or 0)
        except ValueError:
            amount = 0
        parts = damage_parts(f, amount, a.combat_rules_of(cid)["crit"] if f.get("crit") else "dice")
        magical = source_magical(f.get("actor", ""), cid, f.get("src_sel", ""), f.get("type", ""))
        one_key, more = one_add(cid, f, parts) if f.get("one_to") else ("", [])
        out = {}
        for tkey in f.getlist("target")[:30]:
            if not parts:
                break
            d = target_damage(cid, tkey, spell_adds.grown(parts, more) if tkey == one_key else parts, magical, bool(f.get(f"half_{tkey}")) and f.get("gs_half") != "all",
                              spell=f.get("type") == "spell")
            if d:
                out[tkey] = {"total": d["total"], "text": d["text"] + (f" ⚠ {d['warn']}" if d["warn"] else ""), "changed": d["changed"]}
        return {"ok": True, "rows": out}

    def knock_out(st, ctx, is_pc, notes):
        """«Оглушить, а не убить» (1.30): цель с 0 хитов — без сознания и стабильна, без спасбросков от смерти."""
        if a.tracker.current_hp(st, ctx) != 0:
            return False
        a.tracker._add_condition(st, "unconscious")
        if is_pc:
            st["death"] = {"s": 3, "f": 0}
        notes.append(f"{ctx.name}: оглушён, а не убит (без сознания и стабилен).")
        return True

    a.knock_out = knock_out
