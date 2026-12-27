"""Окно «Действие»: чем можно действовать — плитками, а не списками (templates/action.html, static/action-win.js).

Здесь только показ: из того, что отдаёт actor_options (app.py), собираются группы плиток — действия существа, заклинания
по кругам, вся сумка, умения со счётчиками, — и тексты под «?». Запись действия — по-прежнему app.py → action().

item_use(текст) читает, что делает вещь: «2к4+2 лечения», «лечит 1к8+1», «восстанавливает 5 хитов», «10 временных хитов»,
«3к6 огнём в 5 футах, спасбросок Ловкости Сл 12 — половина». Работает и для своих вещей — по полю «Эффект» и по заметке.

Подключение: install(app_module) в конце app.py, после lss_skills и briefs.
"""
import re

from flask import abort, request

from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import multiclass as MC
from turntables import speed_effects

DICE = r"\d+\s*к\s*\d+(?:\s*[+−-]\s*\d+)?|\d+"
TEMP_RX = re.compile(rf"(?P<n>{DICE})\s+временн\w*\s+хит|временн\w*\s+хит\w*[^\d.;]{{0,12}}(?P<m>{DICE})", re.I)
HEAL_RX = [re.compile(rf"(?P<n>{DICE})\s+(?:лечени|исцелени)", re.I),
           re.compile(rf"(?:леч(?:ит|ение|ит вас|ат)|исцел(?:яет|ение|ит)|восстан(?:авливает|овит|овление)|возвраща(?:ет|ют)|верн[её]т|вылечит)\w*"
                      rf"[^\d.;:]{{0,30}}(?P<n>{DICE})(?!\s*(?:заряд|ячей|раз|час|минут|фут))", re.I),
           re.compile(rf"^\s*\+?\s*(?P<n>{DICE})\s+(?:хит|ХП|HP|ОЗ)\w*", re.I)]
HURT_RX = [re.compile(rf"(?P<n>{DICE})\s+(?:\S+\s+)?урон\w*(?P<t>[^.;,]*)", re.I),
           re.compile(rf"урон\w*[^\d.;]{{0,20}}(?P<n>{DICE})(?P<t>[^.;,]*)", re.I),
           re.compile(rf"(?P<n>\d+\s*к\s*\d+(?:\s*[+−-]\s*\d+)?)\s+(?P<t>[а-яё]+)", re.I)]
SAVE_RX = re.compile(r"спасброс\w*\s+(Сил|Лов|Тел|Инт|Муд|Хар|СИЛ|ЛОВ|ТЕЛ|ИНТ|МДР|ХАР)\w*[^.;]{0,20}?Сл\s*(\d+)")
SAVE_AB = {"сил": "str", "лов": "dex", "тел": "con", "инт": "int", "муд": "wis", "мдр": "wis", "хар": "cha"}
AREA_RX = re.compile(r"\bв\s+(?:радиусе\s+)?\d+\s*(?:фут|фт)|радиус\w*\s+\d+|кажд\w+\s+существ", re.I)
AB = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}


def _dice(t):
    return re.sub(r"\s+", "", t or "").replace("−", "-")


def item_use(*texts):
    """{"kind": heal|temp|damage|"", "dice": "2к4+2", "dt": "fire", "ab", "dc", "half", "area"} — по первому тексту, где это сказано."""
    out = {"kind": "", "dice": "", "dt": "", "ab": "", "dc": 0, "half": False, "area": False}
    for raw in texts:
        t = " ".join(str(raw or "").split())
        if not t:
            continue
        low = t.lower()
        if re.match(r"\d+\s+заряд|[+−-]\d+\s+к\s", low) or "попадани" in low or "сопротивлени" in low.split(",")[0]:
            continue                                    # «7 зарядов: «огненный шар», Сл 15», «+1к6 за попадание» — решает тот, кто бьёт
        m = TEMP_RX.search(t)
        if m:
            return dict(out, kind="temp", dice=_dice(m.group("n") or m.group("m")))
        for rx in HEAL_RX:
            m = rx.search(t)
            if m and not re.search(r"ячейк|заряд|кост|предмет", m.group(0).lower()):
                return dict(out, kind="heal", dice=_dice(m.group("n")))
        for rx in HURT_RX:
            m = rx.search(t)
            if not m:
                continue
            dt = CR.dtype_id(m.group("t")) or CR.dtype_id(m.group(0))
            if not dt and "урон" not in m.group(0).lower():
                continue                                # «скорость полёта на 1к4 часа» — не урон
            s = SAVE_RX.search(t)
            out.update(kind="damage", dice=_dice(m.group("n")), dt=dt, area=bool(AREA_RX.search(t)))
            if s:
                out.update(ab=SAVE_AB[s.group(1).lower()], dc=int(s.group(2)), half="половин" in low)
            return out
    return out


def numbers_of(src):
    """Кости удара по частям — окну «Выпало на 1к12 [ ] + 6 = ?»: основной урон, второй вариант (двумя руками) и добавки."""
    alts = [{"n": "Двумя руками", "dice": src["vers"]}] if src.get("vers") else \
        [{"n": x.strip(), "dice": x.strip()} for x in (src.get("alt") or "").split(" или ") if x.strip()]
    extra = []
    for piece in re.finditer(rf"(\d+\s*к\s*\d+(?:\s*[+−-]\s*\d+)?|(?<![к\d])\d+(?!\s*к))\s*([^+\d]*)", src.get("extra") or ""):
        dt = CR.dtype_id(piece.group(2))
        extra.append({"dice": _dice(piece.group(1)), "dt": CR.DTYPE_RU.get(dt, "")})
    return {"base": _dice(src.get("dmg")) if src.get("dmg") not in (None, "—") else "", "alts": alts, "extra": extra}


def first_words(text, limit=190):
    """Начало длинного текста целыми фразами — для «?» и карточки умения."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if out and len(out) + len(s) + 1 > limit:
            break
        out = (out + " " + s).strip()
    return out if len(out) <= limit * 1.5 else out[:limit].rsplit(" ", 1)[0].rstrip(",:;—- ") + "…"


# короткое «что это» у переключателей броска; полный текст — умения и черты героя
TOGGLES = {
    "rage": ("Ярость", "На минуту: преимущество на проверки и спасброски Силы, прибавка к урону от Силы, сопротивление дробящему, "
                       "колющему и рубящему урону. Тратит бонусное действие и одну ярость."),
    "reckless": ("Безрассудная атака", "Весь этот ход вы бьёте с преимуществом: два к20, берётся больший. Но до вашего следующего хода "
                                       "и по вам все бьют с преимуществом."),
    "gwm": ("Мастер большого оружия", "Эта атака на 5 хуже попадает, зато при попадании наносит на 10 урона больше. Только тяжёлым оружием. "
                                      "Крит или убийство даёт ещё одну атаку бонусным действием."),
    "ss": ("Меткий стрелок", "Эта атака на 5 хуже попадает, зато при попадании наносит на 10 урона больше. Только дальнобойным оружием."),
}
# общее действие одной строкой — на карточке выбранного; правило целиком — под «?»
COMMON = {"dash": "Ещё одна скорость движения до конца хода.", "disengage": "До конца хода перемещение не провоцирует атак по возможности.",
          "dodge": "До начала следующего хода атаки по герою с помехой, спасброски ЛОВ с преимуществом.", "help": "Союзник делает следующую проверку или первую атаку по врагу с преимуществом.",
          "hide": "Проверка Скрытности. Пока не обнаружили, герой спрятан.", "ready": "Сработает реакцией, когда наступит условие.", "search": "Проверка Восприятия или Анализа.",
          "use": "Взаимодействие с предметом, на которое нужно действие.", "grapple": "Вместо одной из атак. Цель не больше чем на размер крупнее.",
          "shove": "Вместо одной из атак. Сбить с ног или оттолкнуть на 5 фт.", "disarm": "Вместо одной из атак. Урона нет, предмет падает на землю.",
          "overrun": "Один раз за ход пройти через место врага. Против его Атлетики.", "tumble": "Один раз за ход пройти через место врага. Против его Акробатики.",
          "climb": "На существо крупнее себя: держаться на нём и бить его с преимуществом.", "throw": "Скинуть того, кто на вас держится, на соседнюю клетку."}
MON_GROUPS = [("", "Действия"), ("бонусное: ", "Бонусные"), ("реакция: ", "Реакции"), ("легендарное: ", "Легендарные")]
ITEM_GROUPS = ["Лечат", "Расходники", "Магические", "Остальное"]


def monster_meta(line, save):
    """«+14 · 2к10+8», «Сл 21 ЛОВ · 18к6» — строка справа на плитке действия существа."""
    if save:
        return " · ".join(x for x in (f"Сл {save['dc']} {AB[save['ab']]}", save.get("dmg")) if x)
    p = CR.parse_monster_attack(line)
    return " · ".join(x for x in (CR.fmt(p["bonus"]), p["dmg"]) if x) if p else ""


def monster_line(act, acts):
    """Действие статблока → (строка с числами, спасбросок, текст). Текст — только когда бросать нечего: «Телепортация», «Обнаружение»;
    окно тогда не спрашивает ни цель, ни попадание. «Атака хвостом» без чисел берёт строку «Хвоста» того же существа."""
    line = act.get("l") or ""
    save = CR.parse_monster_save(line)
    if save or CR.parse_monster_attack(line):
        return line, save, ""
    text = act.get("d") or act.get("t") or line
    if re.search(r"соверша\w+ (?:одну )?(?:рукопашную )?атаку", text, re.I) and not re.search(r"\bили\b", text):
        said = f"{act.get('n') or ''} {text}".lower()
        like = [x["l"] for x in acts or [] if x is not act and CR.parse_monster_attack(x.get("l") or "")
                and re.search(r"\b" + re.escape(stem(x.get("n") or "")), said)]
        if len(like) == 1:
            return like[0], None, ""
    return line, None, text or act.get("n") or "Действие"


def stem(name):
    """«Хвост» → «хвост», «Укус (только в облике…)» → «укус», «Когти» → «когт»: начало слова, которое не меняется по падежам."""
    w = name.split(" (")[0].strip().lower()
    return w if len(w) <= 4 else w[:max(4, len(w) - 1)]


def install(a):
    app = a.app

    def monster_groups(opts):
        out = []
        rows = [dict(m, i=i) for i, m in enumerate(opts.get("monster_actions") or [], 1)]
        multi = next((r for r in rows if r["name"] in ("Мультиатака", "Multiattack")), None)
        if multi and len(rows) > 1:                  # это не действие, а правило хода: строкой над плитками
            opts["multi"] = opts.get("multi") or multi["hint"]
            rows.remove(multi)
        for pre, title in MON_GROUPS:
            part = [r for r in rows if r["name"].startswith(pre)] if pre else \
                [r for r in rows if not any(p and r["name"].startswith(p) for p, _ in MON_GROUPS)]
            if part:
                out.append({"title": title, "rows": [dict(r, short=r["name"][len(pre):], meta=monster_meta(r["hint"], r.get("save"))) for r in part]})
        return out

    def spell_levels(lst, pips):
        out = []
        for lvl in sorted({s["level"] for s in lst}):
            out.append({"level": lvl, "name": f"{lvl} круг" if lvl else "Заговоры", "pips": pips.get(lvl), "rows": [s for s in lst if s["level"] == lvl]})
        return out

    def spell_groups(opts):
        """[{"title", "more", "levels": [{level, name, pips: (свободно, всего), rows}]}]: у мультикласса — по классам,
        у существа — свои и отдельно те, что сайт применяет сам (more: свёрнуты, их десятки)."""
        spells = opts.get("spells") or []
        pips = {x["level"]: (x["max"] - x["used"], x["max"]) for x in opts.get("slots") or []}
        if opts.get("is_pc") and opts["ch"]["calc"].get("classes"):
            parts = app.jinja_env.globals["mc_parts"](opts["ch"]["calc"])
            groups, own = [], []
            for p in parts:
                own.append(p["cls"]["id"])
                lst = [s for s in spells if s.get("cls") == p["cls"]["id"]]
                if lst:
                    dc = (p.get("spell") or {}).get("dc")
                    groups.append({"title": f"{p['cls']['name']} {p['level']}" + (f", Сл {dc}" if dc else ""), "more": False, "levels": spell_levels(lst, pips)})
            rest = [s for s in spells if s.get("cls") not in own]
            if rest:
                groups.append({"title": "Не от класса" if groups else "", "more": False, "levels": spell_levels(rest, pips)})
            return groups
        ms = opts.get("mon_spells")
        if opts.get("is_pc"):
            return [{"title": "", "more": False, "levels": spell_levels(spells, pips)}] if spells else []
        n = len(ms["spells"]) if ms else 0
        out = [{"title": "", "more": False, "levels": spell_levels(spells[:n], pips)}] if n else []
        if spells[n:]:
            out.append({"title": "Сайт применяет сам", "more": True, "levels": spell_levels(spells[n:], pips)})
        return out

    def bag(opts):
        """Вся сумка героя группами: [{"title", "rows": [вещь + use, spend, left, max]}]. spend: charges — тратятся заряды,
        one — штука уходит при использовании, keep — вещь остаётся (верёвка, доспех, инструменты)."""
        rows = []
        for it in opts.get("bag") or []:
            d = it.get("data") or {}
            use = item_use(d.get("effect"), d.get("notes") if it["kind"] in ("consumable", "magic", "other", "gear") and not d.get("unid") else "")
            if not use["kind"] and d.get("charges_max"):
                use = wand_spell(d.get("effect")) or use
            spend = "charges" if d.get("charges_max") else "one" if it["kind"] in ("consumable", "ammo") else "keep"
            g = "Лечат" if use["kind"] in ("heal", "temp") or re.search(r"набор целителя", it["name"], re.I) else \
                "Расходники" if it["kind"] == "consumable" else "Магические" if it["kind"] == "magic" or d.get("charges_max") or d.get("magic") else "Остальное"
            meta = f"заряды {d.get('charges') or 0} из {d['charges_max']}" if spend == "charges" else f"×{it['qty']}" if it["qty"] > 1 or spend == "one" else ""
            if use["dice"]:
                meta = " · ".join(x for x in (use["dice"], meta) if x)
            go = speed_effects.item_use(d)          # крылья, сапоги, зелье полёта: скорость на время
            rows.append(dict(it, group=g, use=dict(use, go=go) if go else use, spend=spend, meta=meta))
        return [{"title": g, "rows": [r for r in rows if r["group"] == g]} for g in ITEM_GROUPS if any(r["group"] == g for r in rows)]

    def wand_spell(effect):
        """«7 зарядов: «огненный шар», Сл 15» — жезл одного заклинания: кости, спасбросок и прибавка за лишний заряд — из чисел
        заклинания. Несколько заклинаний или нет Сл — решает тот, кто бьёт."""
        names, dc = re.findall(r"«([^»]+)»", effect or ""), re.search(r"Сл\s*(\d+)", effect or "")
        sp = next((s for s in D.SPELLS if s["name"].lower() == names[0].lower()), None) if len(names) == 1 and dc else None
        n = a.spell_numbers_cast(sp["id"]) if sp else None
        if not n or not n.get("save") or not n.get("dmg"):
            return None
        return {"kind": "damage", "dice": n["dmg"], "dt": n.get("dt") or "", "ab": n["save"], "dc": int(dc.group(1)), "half": bool(n.get("half")), "area": True, "up": n.get("up") or ""}

    def features(opts):
        """Умения группами: название, пересказ, полный текст, счётчик, «в броске атаки» (tog — ключ переключателя)."""
        if not opts.get("abilities"):
            return []
        if opts.get("pal"):                    # напарник: умения его класса, счётчик — в той же строке
            rows, res = [], list(opts.get("res_all") or [])
            have = {r.get("key") for r in res}                # как у героя: счётчика ещё нет в трекере — запас полный
            res += [{"key": k, "name": n, "cur": mx, "max": mx} for k, n, mx, _back in opts["pal"].get("presets") or [] if k not in have]
            for ab in opts["abilities"]:
                r = D.counter_for(res, ab["name"])
                rows.append(dict(ab, short=ab["desc"], left=r["cur"] if r else None, max=r["max"] if r else None, tog="", does=[],
                                 meta=" · ".join(x for x in (f"{r['cur']} из {r['max']}" if r else "", {"bonus": "бонусное", "reaction": "реакция"}.get(ab["econ"], "")) if x)))
            return [{"title": "Умения напарника", "rows": rows}] if rows else []
        from turntables import lss_skills
        ch, short = opts["ch"], {}
        try:
            for g in lss_skills.groups(ch, a.class_passport(ch)):
                for r in g["rows"]:
                    short.setdefault(r["name"], r["text"])
        except (KeyError, TypeError, ValueError):
            short = {}                                  # пересказы — удобство: без них показываем начало текста
        res, out = list(opts.get("res_all") or []), []
        have = {r.get("key") for r in res}                # счётчик заводится при первой трате: до неё запас полный
        res += [{"key": p[0], "name": p[1], "cur": D.filled(p), "max": p[2]} for p in D.resource_presets(ch.get("data") or {}, ch["calc"]) if p[0] not in have]
        tog = {v[0]: k for k, v in TOGGLES.items() if k != "rage"}
        for ab in opts["abilities"]:
            r = D.counter_for(res, ab["name"])
            row = dict(ab, short=short.get(ab["name"]) or first_words(ab["desc"]), left=r["cur"] if r else None, max=r["max"] if r else None,
                       tog=tog.get(ab["name"], ""), does=[])
            if ab["name"] == "Ярость" and r:
                row["does"] = [f"+{CR.rage_damage(ch['calc'])} к урону в броске атаки", "сопротивления, когда герой получает урон", "счётчик ярости −1"]
            row["meta"] = " · ".join(x for x in (f"{r['cur']} из {r['max']}" if r else "", "в броске атаки" if row["tog"] else
                                                 {"bonus": "бонусное", "reaction": "реакция"}.get(ab["econ"], "")) if x)
            g = next((x for x in out if x["title"] == ab["group"]), None)
            if g is None:
                out.append({"title": ab["group"], "rows": [row]})
            else:
                g["rows"].append(row)
        return out

    def with_mod(opts, d):
        """Сл и атака заклинателя вместе с модификатором его характеристики: «1к8 + 4» складывает сайт."""
        if d and opts.get("is_pc"):
            m = next((D.mod(x["score"]) for x in opts["ch"]["calc"]["abilities"] if x["name"] == d.get("ability")), None)
            if m is not None:
                d["mod"] = m
        return d

    def cast_numbers(opts):
        """Дополняет opts["spell_attack"] модификатором; возвращает прибавку к проверке «Контрзаклинания»: модификатор, у мага
        ограждения с 10 уровня — и бонус мастерства, у барда со 2 — половина бонуса («Мастер на все руки»)."""
        if opts.get("pal"):
            return opts["pal"].get("mod") or 0
        if not opts.get("is_pc"):
            return (opts.get("mon_spells") or {}).get("mod") or 0          # существо из бестиария: модификатор из статблока
        calc, sa = opts["ch"]["calc"], opts.get("spell_attack")
        if sa:
            opts["spell_attack"] = with_mod(opts, dict(sa))
        from turntables import hero_gifts
        own = with_mod(opts, hero_gifts.nums(calc, "counterspell", "slot")) or opts.get("spell_attack") or {}
        m, prof = own.get("mod") or 0, calc.get("prof_n", 2)
        return m + (prof if MC.sub_lv(calc, "wizard", "abjuration", "Улучшенное ограждение") >= 10 else prof // 2 if MC.lv(calc, "bard", "Мастер на все руки") >= 2 else 0)

    def weapon_save(w):
        """«Сл 13 ЛОВ» вместо бонуса атаки («Оружие дыхания», «Кислотный плевок») → спасбросок целей; половину урона при успехе
        даёт дыхание, а не плевок."""
        m = re.match(r"Сл (\d+) ([А-ЯЁ]{3})", str(w.get("to_hit") or ""))
        ab = {v: k for k, v in AB.items()}.get(m.group(2)) if m else None
        if not ab:
            return None
        return {"ab": ab, "dc": int(m.group(1)), "dmg": w.get("damage") or "", "dtype": w.get("dtype") or "", "extra": [], "cond": "", "repeat": False,
                "half": w["id"] == "breath" or "половин" in " ".join(w.get("notes") or []).lower()}

    a.action_with_mod, a.action_cast_numbers, a.action_weapon_save = with_mod, cast_numbers, weapon_save

    app.jinja_env.globals.update(aw_monsters=monster_groups, aw_spells=spell_groups, aw_bag=bag, aw_features=features, aw_common=COMMON)

    def about_toggle(ch, key):
        """«?» у переключателя: название, коротко и полный текст умения или черты героя."""
        name, short = TOGGLES.get(key, ("", ""))
        full = next((x["desc"] for x in a.char_abilities(ch) if x["name"] == name), "")
        if not full:                                    # черта могла не попасть в активные умения
            full = next((f.get("desc") or "" for f in ch["calc"].get("feats") or [] if f.get("name") == name), "")
        return {"name": name, "short": short, "full": a.rules_text.plain(full) if full else ""}

    a.action_about_toggle = about_toggle

    @app.route("/campaign/<int:cid>/action/about")
    @a.login_required
    def action_about(cid):
        """Текст под «?» в окне «Действие»: заклинание справочника или переключатель броска. Читает — по нажатию."""
        c = a.get_campaign(cid)
        akey = request.args.get("actor", "")
        if not a.can_act_key(akey, c):
            abort(403)
        kind, key = request.args.get("kind", ""), request.args.get("id", "")
        if kind == "spell":
            sp = D.SPELLS_BY_ID.get(key)
            if sp is None or a.own_spell_hidden(key):          # черновик Мастера — как если бы такого заклинания не было
                abort(404)
            meta = [f"{sp['level']} круг" if sp["level"] else "заговор", sp["time"].split(",")[0], sp["range"], sp["duration"], sp["components"] + (f" ({sp['material']})" if sp.get("material") else "")]
            full = sp["desc"] + (f"\n\nНа более высоких кругах. {sp['higher']}" if sp.get("higher") else "")
            return {"ok": True, "name": sp["name"], "meta": " · ".join(x for x in meta if x), "short": sp.get("summary") or "", "full": a.rules_text.plain(full)}
        if kind == "tog" and akey.startswith("pc:"):
            t = about_toggle(a.get_character(int(akey[3:])), key)
            if t["name"]:
                return dict(t, ok=True, meta="")
        abort(404)

    a.action_item_use = item_use
