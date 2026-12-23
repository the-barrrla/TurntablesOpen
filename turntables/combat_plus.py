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

from turntables import action_win
from turntables import combat_rules as CR
from turntables import counterspell as _CS
from turntables import feat_hints as FH
from turntables import hero_gifts
from turntables import magic_items
from turntables import marks as M
from turntables import multiclass as MC
from turntables import subclass_mech as SM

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

    # ---------------- кто есть кто ----------------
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
            out.update(name=row["name"] if a.is_admin() else a.npc_display(row), st=st, npc=row,
                       ac=CR.to_int(jload(row["data"]).get("ac")))
        elif kind == "en":
            cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
            row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (ref, cb["id"])).fetchone() if cb else None
            if not row:
                return None
            st = a.tracker.normalize(jload(row["state"]))
            mon = a.bestiary.get(row["monster"], db) if row["monster"] else None
            out.update(name=row["name"], st=st, mon=mon, ac=row["ac"] if row["ac"] is not None else (mon or {}).get("ac"), row=row)
            if mon:
                out["defenses"] = CR.monster_defenses(mon)
            CR.mark_defenses(out["defenses"], st.get("marks"))       # «Каменная кожа», «Защита от энергии» на враге
        else:
            return None
        st = out["st"]
        out["conds"] = {c["key"] for c in st["conditions"]}
        out["marks"] = st.get("marks") or []
        if kind == "pc":
            out["defenses"] = CR.pc_defenses(out["calc"], out["conds"], out["marks"], raging=bool(st.get("toggles", {}).get("rage")))
        elif kind == "npc":
            out["defenses"] = CR.pc_defenses({}, out["conds"], out["marks"])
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
                            "thrown": "thrown" in props, "magical": bool(d.get("magic")), "heavy": "heavy" in props,
                            "finesse": "finesse" in props, "light": "light" in props, "proficient": bool(w.get("proficient", True)),
                            "ability": w.get("ability", "str"), "ammo": "ammunition" in props,
                            "silver": bool(d.get("silvered")), "crit_from": crit_from, "extra": w.get("extra") or "",
                            "notes": w.get("notes") or [], "weapon": not w.get("spell"), "res": w.get("res") or "", "item": w["id"] if isinstance(w["id"], int) else None,
                            "srd": w.get("srd") or "", "spell": bool(w.get("spell")), "charge": magic_items.charge_hits(d), "worn": worn})      # посох ударов: заряды в удар
            mods = {x["id"]: a.dnd_data.mod(x["score"]) for x in calc["abilities"]}
            unarmed = next((w for w in opts["weapons"] if w.get("srd") == "unarmed"), None)
            for mid, mname in a.fx_hits.MELEE:
                bonus = CR.to_int(unarmed["to_hit"], 0) if unarmed else mods["str"] + calc.get("prof_n", 2)
                dmg = unarmed["damage"] if unarmed else str(max(1, 1 + mods["str"]))
                out.append({"sel": f"src-melee={mid}", "name": mname, "bonus": bonus, "dmg": dmg, "dtype": "дробящий", "melee": True,
                            "ranged": False, "magical": False, "crit_from": crit_from, "extra": "", "notes": [], "weapon": False,
                            "ability": (unarmed or {}).get("ability", "str"), "worn": worn})
        magic = companion_magic(akey)
        for i, act in enumerate(opts.get("monster_actions") or [], 1):
            p = CR.parse_monster_attack(act.get("hint"))
            if p:
                out.append({"sel": f"src-monster={i}", "name": act["name"], "bonus": p["bonus"], "dmg": p["dmg"], "dtype": p["dtype"],
                            "melee": p["melee"], "ranged": p["ranged"] and not p["both"], "thrown": p["both"], "magical": magic,
                            "crit_from": 20, "reach": p["reach"],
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
            sa = hero_gifts.nums(opts["ch"]["calc"], sid, way or None) or sa
        lvl = int(slot) if str(slot).isdigit() else (opts.get("pact") or {}).get("level") if slot == "pact" else None
        level = opts["ch"]["calc"]["level"] if opts.get("is_pc") else (opts.get("mon_spells") or {}).get("level") or 1
        dmg = _SN.dice_at(n, sp["level"], lvl, level)["dmg"]
        ab = next((x["id"] for x in a.dnd_data.ABILITIES if x["name"] == sa.get("ability")), "int")
        return {"sel": f"src-spell={sid}", "name": sp["name"], "bonus": CR.to_int(sa.get("attack"), 0), "dmg": dmg, "vers": "", "dtype": CR.DTYPE_RU.get(n.get("dt"), ""),
                "melee": n["atk"] == "melee", "ranged": n["atk"] == "ranged", "thrown": False, "magical": True, "heavy": False, "finesse": False, "light": False,
                "proficient": True, "ability": ab, "ammo": False, "silver": False, "extra": "", "notes": [], "weapon": False, "res": "", "item": None, "srd": "",
                "crit_from": 20, "spell": True, "cast": True, "charge": None, "worn": []}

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
        att, tgt = creature(akey, cid), creature(tkey, cid)
        if not att or not tgt:
            return None
        src = spell_source(cid, akey, sel[10:], slot, way) if sel.startswith("src-spell=") else next((s for s in sources(akey, cid) if s["sel"] == sel), None)
        if src is None:
            return None
        melee = src["melee"] and not (thrown and src.get("thrown"))
        ranged = src["ranged"] or bool(thrown and src.get("thrown"))
        field = field_pair(cid, akey, tkey)
        calc = att.get("calc") or {}
        assassin = MC.sub_lv(calc, "rogue", "assassin") >= 3
        live = {t["key"]: True for t in CR.toggles_for(calc, dict(src, melee=melee, ranged=ranged), att["st"].get("toggles"))
                if t["on"] and t["ok"]} if att["kind"] == "pc" else {}       # тумблер действует, только если он есть у героя и подходит атаке
        reasons = CR.attack_reasons(att["conds"], att["st"]["exhaustion"], tgt["conds"], melee, ranged, att["marks"], tgt["marks"], tkey,
                                    field, live, surprised(cid, tkey) or (assassin and not_acted(cid, tkey)), assassin,
                                    src.get("ability") or ("dex" if ranged else "str"))
        reasons, freed = FH.reasons(calc, reasons) if att["kind"] == "pc" and ranged else (reasons, [])
        reasons += SM.target_reasons(tgt["marks"], akey)     # «Обет вражды»: ваши атаки по цели — с преимуществом
        auto, auto_why = CR.auto_crit(tgt["conds"], melee, (field or {}).get("ft"))
        if assassin and surprised(cid, tkey):
            auto, auto_why = True, "Убийство: попадание по застигнутому врасплох — критическое"
        cover = ((field or {}).get("cover") or {}).get("ac") or 0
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
        if att["kind"] == "pc":                   # тумблеры: «Мастер большого оружия», «Меткий стрелок», «Ярость»
            bonus, plus, tnotes = CR.apply_toggles(src, att["st"].get("toggles"), calc)
            src = dict(src, bonus=bonus, notes=list(src.get("notes") or []) + tnotes,
                       dmg=CR.add_mod(src["dmg"], plus), vers=CR.add_mod(src.get("vers") or "", plus))
            for why, n in M.plain_mods(att["marks"], "atk"):          # глазная гниль: −1 к атакам (turntables/diseases.py)
                src = dict(src, bonus=(src.get("bonus") or 0) + n, notes=list(src.get("notes") or []) + [f"{why}: {CR.fmt(n)} к атаке, уже в бонусе"])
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
            next(({"cur": p[2], "max": p[2], "reset": p[3]} for p in ctx.presets if p[0] == w["res"]), {"cur": 0, "max": 0, "reset": "long"})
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
        if mode != "normal" and d2 is None:
            return {"ok": False, "error": "Бросьте два к20: " + ("берётся больший." if mode == "adv" else "берётся меньший.")}, 400
        auto = s["auto"] and f.get("autocrit", "1") == "1"
        cover = CR.to_int(f.get("cover"), s["cover"]) if a.is_admin() else s["cover"]
        ac = s["tgt"]["ac"] + (cover or 0) if s["tgt"]["ac"] is not None else None
        bonus = s["src"]["bonus"] + CR.to_int(f.get("extra_bonus"), 0)
        r = CR.roll_attack(d1, d2, mode, bonus, ac, s["src"]["crit_from"], auto)
        verdict = "критическое попадание!" if r["crit"] else "попадание" if r["hit"] else "промах"
        public = f"{s['tgt']['name']}: {verdict}" + (" (натуральная 1)" if r["nat1"] else "")
        gm_text = (f"🎯 {s['att']['name']} → {s['tgt']['name']} ({s['src']['name']}): к20 {r['dice']} {CR.fmt(bonus)} = {r['total']}"
                   + (f" против КД {ac}" + (f" (с укрытием +{cover})" if cover else "") if ac is not None else " (КД цели неизвестен)")
                   + f" — {verdict.rstrip('!')}" + (f"; {mode_text}" if mode_text else ""))
        db = get_db()
        data = {"d1": d1, "d2": d2, "mode": mode, "bonus": bonus, "total": r["total"], "ac": ac, "hit": r["hit"], "crit": r["crit"],
                "nat1": r["nat1"], "nat20": r["nat20"], "src": s["src"]["sel"], "name": s["src"]["name"], "melee": s["melee"], "ranged": s["ranged"],
                "dtype": s["src"]["dtype"], "dts": CR.types_all(f"{s['src']['dmg']} + {s['src']['dtype']}"), "crit_from": s["src"]["crit_from"], "auto": bool(auto),
                "reasons": [x["id"] for x in s["reasons"] if (x["on"] if on is None else x["id"] in on)], "at": time.time()}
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
        M.add(st, "reckless", "Безрассудная атака: атаки по нему с преимуществом", src=akey, until=until, rounds=None if until else 1)
        a.save_char_state(att["ch"]["id"], st)

    def attack_count(cid, akey, att):
        """{"n": сделано атак этим действием, "max": сколько даёт действие «Атака»}."""
        mx = CR.attacks_per_action(att["calc"]) if att.get("calc") else 1
        cb, row = cb_row(cid, akey)
        econ = jload(row["econ"]) if row else {}
        return {"n": econ.get("atk", 0), "max": mx}

    def addons(cid, akey, s, crit=False, nat20=False):
        att, tgt = s["att"], s["tgt"]
        if att["kind"] != "pc":
            return []
        calc, st = att["calc"], att["st"]
        cb, row = cb_row(cid, akey)
        econ = jload(row["econ"]) if row else {}
        used = {k for k, v in econ.items() if cb and v == turn_key(cb) and (k in ("sneak", "colossus") or k.startswith("fx:"))}
        tv = a.tracker_view(att["ch"])
        slots = [x["level"] for x in tv["slots"] if x["max"] - x["used"] > 0]
        if tv.get("pact") and tv["pact"]["used"] < tv["pact"]["count"]:
            slots.append(tv["pact"]["level"])
        res = {r["key"]: r["cur"] for r in st["resources"] if r.get("key")}
        for p in a.dnd_data.resource_presets(att["ch"]["data"], calc):
            res.setdefault(p[0], p[2])
        foe = foe_facts(tgt)
        out = CR.addons_for(calc, s["src"], (st.get("conc") or {}).get("spell", ""), slots, res,
                             (tgt.get("mon") or {}).get("type_key", ""), foe["hurt"], used,
                             ctx={"toggles": st.get("toggles") or {}, "marks": st.get("marks") or [], "tmarks": tgt.get("marks") or [],
                                  "akey": akey, "round": cb["round"] if cb else None, "crit": crit, "nat20": nat20, **foe,
                                  "reacted": bool(econ.get("reaction") or M.no_reaction(st.get("marks")))})
        if s["src"].get("cast"):          # к лучу заклинания подходит «Сглаз», но не удары оружием
            out = [x for x in out if x["ok"] and x["id"] not in ("sneak", "stun", "hm", "colossus", "maneuver") and not x["id"].startswith("smite")]
        return out

    def rage_on(cid, ch, akey, st):
        """Герой впал в ярость: метка на 10 раундов и переключатель — по нему считаются урон и сопротивления. Один путь для
        переключателя в броске атаки и для умения «Ярость» в окне «Действие». Трату ярости списывает вызвавший.
        True — у Пути дикой магии открылось окно «Всплеск дикости»."""
        M.add(st, "rage", "Ярость: сопротивление дробящему, колющему, рубящему; преимущество на проверки и спасброски Силы",
              src=akey, rounds=10)
        st["toggles"]["rage"] = True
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
            if rage_on(cid, ch, akey, st):        # Путь дикой магии: «Всплеск дикости» — окно игроку «бросьте к8»
                lines[-1] += "; всплеск дикости — ждём к8"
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
        у «Ошеломляющего удара» — состояние на цели и повторный спасбросок. Возвращает список названий для лога."""
        target_key = atk["target"]
        if not opts.get("is_pc") or not ids:
            return []
        db = get_db()
        cb, row = cb_row(cid, akey)
        names = []
        calc = opts["ch"]["calc"]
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
                spent, err = a.spend_resource(a_st, a_ctx, key, n)
                if err:
                    gm_notes.append(f"{a_ctx.name}: {err}")
                    continue
                spends.append(spent)
                names.append({"stun": "Ошеломляющий удар", "maneuver": "Приём мастера боевых искусств"}[aid])
                if aid == "stun" and target_key:
                    stun(cid, target_key, calc, row, pub_notes)
            elif aid.startswith("fx:"):           # добавка из данных умения
                spec = next((h for h in CR.on_hit_specs(calc) if "fx:" + h["key"] == aid), None)
                if spec is None:
                    continue
                per_turn = spec.get("per", "turn") == "turn"
                econ = jload(db.execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"]) if row and cb else {}
                if per_turn and cb and econ.get(aid) == turn_key(cb):
                    gm_notes.append(f"{a_ctx.name}: «{spec['name']}» уже был в этот ход — не засчитан.")
                    continue
                if spec.get("res"):
                    spent, err = a.spend_resource(a_st, a_ctx, spec["res"], spec.get("n", 1))
                    if err:
                        gm_notes.append(f"{a_ctx.name}: {spec['name']} — {err}")
                        continue
                    spends.append(spent)
                names.append(spec["name"])
                if spec.get("burn"):          # яд на оружии действует один раз — своя метка снята
                    a_st["marks"] = [m for m in a_st.get("marks") or [] if m.get("sp") != spec["key"]]
                if spec.get("save") and target_key:          # спасбросок цели: окно — после записи урона (hit_saves)
                    opts.setdefault("hit_saves", []).append(spec)
                if spec.get("heal"):
                    opts.setdefault("hit_heal", []).append((aid, spec))
                if spec.get("tmark") and target_key:
                    hit_mark(cid, target_key, spec, akey, a_ctx.name, row)
                if per_turn and row and cb:
                    econ[aid] = turn_key(cb)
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
                                          [{"n": n, "dt": dt}] if n else [], h.get("dt", "") if n else "", s.get("cond", ""), [tkey], magical,
                                          spell=bool(h.get("item")),          # свойство вещи — магия: «Сопротивление магии» помогает и от него
                                          cond_opt=(rounds, until, again), mark=mark, slay=slay, leech=bool(s.get("leech")))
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
            n = d["total"] if d else n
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
        kw = dict(spec["tmark"])
        t_st["marks"] = [m for m in t_st.get("marks") or [] if not (m.get("sp") == spec["key"] and m.get("src") == akey)]
        when = kw.pop("until", "start")
        skip = 1 if when == "end" and row and SM.turn_now(cid) == row["id"] else 0          # сейчас ещё этот ход, а нужен конец следующего
        M.add(t_st, "other", kw.pop("t"), sp=spec["key"], src=akey, src_name=a_name, same=False, rounds=None if row or not when else 1,
              until={"who": f"cb:{row['id']}", "when": when, "skip": skip} if row and when else None, **kw)
        t_save()

    def stun(cid, tkey, calc, actor_row, notes):
        """«Ошеломляющий удар»: цель ошеломлена до конца следующего хода монаха, спасбросок ТЕЛ снимает."""
        mods = {x["id"]: a.dnd_data.mod(x["score"]) for x in calc["abilities"]}
        dc = 8 + calc.get("prof_n", 2) + mods["wis"]
        subj = a.subject_by_key(tkey, cid, a.Snapshot())
        if not subj:
            return
        t_st, t_ctx, t_save, t_gm, t_pub, t_cb = subj
        until = {"who": f"cb:{actor_row['id']}", "when": "end", "skip": 1, "label": "до конца следующего хода монаха"} if actor_row else None
        a.tracker.add_condition(t_st, t_ctx, "stunned", None if until else 1, until, [])
        t_save()
        cb = get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb and t_cb:
            prompts = a.combat_prompts(cb)
            prompts.append({"id": a.secrets.token_hex(4), "type": "save", "cb": t_cb, "cond": "stunned", "ab": "con", "dc": dc, "when": "now"})
            get_db().execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))
        notes.append(f"{t_pub}: Ошеломляющий удар, спасбросок Телосложения Сл {dc}. При провале ошеломлён до конца следующего хода монаха.")

    def chain_attack(cid, akey, econ_slot, opts):
        """Действие «Атака» с несколькими атаками: (сделано, сколько всего) после записи этой атаки или None."""
        if econ_slot not in ("action", "attack") or not opts.get("is_pc"):
            return None
        cb, row = cb_row(cid, akey)
        if not row:
            return None
        econ = jload(get_db().execute("SELECT econ FROM combatants WHERE id = ?", (row["id"],)).fetchone()["econ"])
        econ["atk"] = (econ.get("atk", 0) if econ_slot == "attack" else 0) + 1
        get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
        return econ["atk"], CR.attacks_per_action(opts["ch"]["calc"])

    a.chain_attack = chain_attack

    from turntables import roll_extras       # добавки к броску: «Везунчик», чужие кубики
    roll_extras.install(a)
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
        return [p for p in out if p["n"]]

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
                return bool(row and jload(row["data"]).get("magic"))
        if src_sel.startswith("src-monster="):
            return companion_magic(akey)
        return src_sel.startswith("src-item=")

    a.source_magical = source_magical

    def target_damage(cid, tkey, parts, magical, halve=False, extra=()):
        """Расчёт урона по цели с её сопротивлениями, уязвимостями и иммунитетами:
        {"total", "text", "mod" (r/v/i для анимации), "changed", "warn"} или None, если цель неизвестна.
        extra — виды урона, к которым на этот раз есть сопротивление (реакция цели)."""
        c = creature(tkey, cid)
        if c is None:
            return None
        defs, warn = c["defenses"], ""
        if extra:
            defs = dict(defs, res=dict(defs["res"], all=defs["res"]["all"] | set(extra)))
        rows = []
        for p in parts:
            rows.append({"n": p["n"], "dt": p["dt"]})
            if len(p["dts"]) > 1:
                mods = {CR.apply_damage([{"n": 2, "dt": t}], defs, magical)["rows"][0]["mod"] for t in p["dts"]}
                if len(mods) > 1:
                    warn = f"у цели разная защита от «{p['ru']}»: разделите урон по видам («+ ещё вид»)"
        r = CR.apply_damage(rows, defs, magical, halve=halve)
        changed = any(x["mod"] for x in r["rows"])
        return {"total": r["total"], "text": f"{c['name']}: {r['text']}", "mod": CR.hit_mod_of(r["rows"]), "changed": changed, "warn": warn,
                "rows": r["rows"]}

    a.target_damage = target_damage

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
        out = {}
        for tkey in f.getlist("target")[:30]:
            if not parts:
                break
            d = target_damage(cid, tkey, parts, magical, bool(f.get(f"half_{tkey}")) and f.get("gs_half") != "all")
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
