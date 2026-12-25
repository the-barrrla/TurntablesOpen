"""Яды в игре: яд на клинке, спасбросок от яда, добыть яд. Данные — turntables/poisons_data.py.

Яд на клинке. У флакона с ядом для оружия — «Нанести»: выбирают рубящее или колющее оружие либо боеприпас. В бою это
действие. Яд лежит в данных оружия (items.data["poison"]) и держится до первого попадания (простой яд — минуту, каждое
попадание); промах его не тратит. После попадания в окне броска атаки у яда своя строка со своим полем: кости яда на
крите не удваиваются. Запись действия снимает яд и ставит ждущий спасбросок (poison_saves): за врага его вписывает
Мастер, за героя — игрок. Урон ядом считается после защит цели.

Укус ядовитого существа — та же дорога: действие берётся из строки статблока (poisons_data.parse_hit_save).

Добыть яд: после боя с ядовитым существом Мастер видит полосу «можно добыть яд», герой бросает Природу Сл 20:
успех — флакон в сумке, провал на 5 и больше — яд достаётся ему самому.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/afflictions.py.
"""
import json
import re

from flask import abort, request, url_for

from turntables import auras
from turntables import combat_rules as CR
from turntables import marks as M
from turntables import money
from turntables import poisons_data as P
from turntables import tracker as T
from turntables.chase_rules import ask_roll
from turntables.marking import INCAP

SCHEMA = """
CREATE TABLE IF NOT EXISTS poison_saves (       -- ждущие спасброски от яда: клинок, укус, облако, неудачная добыча
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    who          TEXT NOT NULL,                    -- pc:ID | npc:ID | en:ID
    data         TEXT NOT NULL DEFAULT '{}',
    status       TEXT NOT NULL DEFAULT 'open',     -- open | done | skipped
    created_at   TEXT NOT NULL
);
"""
AMMO_WORDS = {"стрел": ("Одна стрела", "Три стрелы"), "болт": ("Один болт", "Три болта"), "игл": ("Одна игла", "Три иглы")}
VS_POISON = re.compile(r"преимуществ[^.;]*(?:яд|отравл)|(?:яд|отравл)[^.;]*преимуществ", re.I)


def jl(s):
    try:
        return json.loads(s or "{}")
    except ValueError:
        return {}


def ammo_word(name):
    low = (name or "").lower()
    return next((v for k, v in AMMO_WORDS.items() if k in low), None)


def can_coat(kind, name, d):
    """На что ложится яд: рубящее и колющее оружие, стрелы, болты, иглы. Дробящее и сами луки — нет."""
    if kind == "ammo":
        return bool(ammo_word(name))
    if kind not in ("weapon", "magic") or not d.get("damage") or "ammunition" in (d.get("props") or []):
        return False
    return (d.get("dtype") or "").lower().startswith(("колющ", "рубящ"))


POTENT, POTENT_NAME = "potent_poison", "Сильнодействующий яд"          # дозы черты «Отравитель»


def install(a):
    app, get_db = a.app, a.get_db

    def combat_of(cid):
        return get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()

    def item_row(iid):
        row = get_db().execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc'", (iid,)).fetchone()
        return (row, jl(row["data"])) if row else (None, {})

    def put_data(iid, data):
        get_db().execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), iid))

    # ---------------- яд на оружии ----------------
    def coat_on(d, cid):
        """Яд на оружии сейчас: запись с left («до первого попадания», «ещё 7 раундов») или None — нет или высох."""
        rec = d.get("poison") if isinstance(d.get("poison"), dict) else None
        if not rec:
            return None
        if not rec.get("hold"):
            n = rec.get("n")
            return dict(rec, left="до первого попадания" + (f", {n} шт." if n and n > 1 else ""))
        if rec.get("cb"):
            cb = combat_of(cid)
            left = 10 * rec["hold"] - (cb["round"] - rec.get("r", 1)) if cb and cb["id"] == rec["cb"] else 0
            return dict(rec, left=f"ещё {left} р., каждое попадание") if left > 0 else None
        return dict(rec, left="минуту, каждое попадание")

    def may_know(ch):
        me = a.current_user()
        return a.is_admin() or bool(me and me["id"] == ch["owner_id"])

    def coat_view(it, ch):
        """Метка «змеиный яд» на оружии: видят владелец и Мастер."""
        rec = coat_on((it.get("data") if isinstance(it, dict) else jl(it["data"])) or {}, ch["campaign_id"])
        if not rec or not may_know(ch) and a.aff_knob(ch["campaign_id"], "af_blade") != "all":
            return None
        return {"name": rec["name"], "text": f"Яд: Сл {rec['dc']}, {P.brief(rec)}", "left": rec["left"]}

    def flask_view(it, ch):
        """Флакон с ядом для оружия — показать «Нанести». Неопознанный флакон себя не выдаёт."""
        d = it.get("data") or {}
        p = P.of_item(d, it.get("name")) if not d.get("unid") else None
        return p if p and p.get("kind") == "injury" and it.get("qty") and may_know(ch) else None

    app.jinja_env.globals.update(poison_coat=coat_view, poison_flask=flask_view)

    def dose(p, cid):
        """Сколько стрел покрывает флакон: простой — три, книжный — как выбрано в настройках кампании."""
        return p.get("ammo") or int(a.aff_knob(cid, "af_ammo"))

    def targets_for(ch, p):
        out = []
        for it in a.load_items(ch["id"]):
            d = it.get("data") or {}
            if not it.get("qty") or not can_coat(it["kind"], it["name"], d):
                continue
            was = coat_on(d, ch["campaign_id"])
            tail = "держится минуту" if p.get("hold") else "держится до первого попадания"
            if it["kind"] == "ammo":
                n = min(it["qty"], dose(p, ch["campaign_id"]))
                name = ammo_word(it["name"])[1 if n == 3 else 0] if n in (1, 3) else f"{it['name']}: {n} шт."
                tail = f"из {it['qty']}, " + ("держится минуту" if p.get("hold") else "тоже до первого попадания")
            else:
                name = it["name"]
            out.append({"id": it["id"], "name": name, "sub": tail + (f"; сейчас: {was['name'].lower()}, новый заменит" if was else ""),
                        "on": bool(d.get("equipped")), "ammo": it["kind"] == "ammo"})
        return sorted(out, key=lambda x: (x["ammo"], not x["on"]))

    @app.route("/item/<int:iid>/poison", methods=["GET", "POST"])
    @a.login_required
    def item_poison(iid):
        """«Нанести»: GET — на что можно, POST — нанести (target — предмет). Флакон тратится, в бою уходит действие."""
        row, d = item_row(iid)
        if row is None:
            abort(404)
        ch = a.get_character(row["owner_id"])
        if not a.can_edit(ch):
            abort(403)
        cid = ch["campaign_id"]
        p = P.of_item(d, row["name"]) if not d.get("unid") else None
        if p is None or p.get("kind") != "injury":
            return a.item_back(ch, error="Это не яд для оружия.")
        cb, crow = a.combat_row_of(cid, f"pc:{ch['id']}")
        if request.method == "GET":
            return {"ok": True, "name": row["name"], "text": p.get("text", ""), "targets": targets_for(ch, p), "combat": crow is not None}
        if row["qty"] < 1:
            return a.item_back(ch, error=f"«{row['name']}»: флакон пуст.")
        t, td = item_row(request.form.get("target", type=int) or 0)
        if t is None or t["owner_id"] != ch["id"] or not t["qty"] or not can_coat(t["kind"], t["name"], td):
            return a.item_back(ch, error="Выберите рубящее или колющее оружие либо боеприпас.")
        snap = a.Snapshot().item(iid).item(t["id"])
        rec = {k: p[k] for k in P.SPEC_KEYS if k in p and k not in ("text", "price", "kind")}
        rec["name"] = row["name"] if not row["name"].lower().startswith("яд, прост") else "Простой яд"
        if t["kind"] == "ammo":
            rec["n"] = min(t["qty"], dose(p, cid))
        if p.get("hold") and cb is not None:
            rec.update(cb=cb["id"], r=cb["round"])
        td["poison"] = rec
        put_data(t["id"], td)
        get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (iid,))
        what = t["name"] if t["kind"] != "ammo" else f"{t['name']} ({rec['n']} шт.)"
        tail = ""
        if crow is not None:
            snap.combat(cid)
            econ = jl(crow["econ"])
            what_econ = "bonus" if "poisoner" in map(a.dnd_data.feat_kind, ch["calc"].get("feat_ids") or []) else "action"     # черта «Отравитель»
            tail = (", бонусное действие" if what_econ == "bonus" else ", действие") + (" (уже было потрачено)" if econ.get(what_econ) else "")
            econ[what_econ] = True
            get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), crow["id"]))
        a.log_event(cid, f"{ch['name']}: яд на оружии — «{rec['name']}», {what}{tail}", kind="item", undo=snap.dump(),
                    private_to=None if a.aff_knob(cid, "af_blade") == "all" else ch["owner_id"])
        get_db().commit()
        return a.item_back(ch, ok=f"{what}: {rec['name'].lower()} нанесён.")

    @app.route("/item/<int:iid>/poison/wipe", methods=["POST"])
    @a.login_required
    def item_poison_wipe(iid):
        """«Стереть яд» с оружия."""
        row, d = item_row(iid)
        if row is None:
            abort(404)
        ch = a.get_character(row["owner_id"])
        if not a.can_edit(ch):
            abort(403)
        rec = d.pop("poison", None)
        if not rec:
            return a.item_back(ch)
        snap = a.Snapshot().item(iid)
        put_data(iid, d)
        a.log_event(ch["campaign_id"], f"{ch['name']}: яд стёрт — «{rec.get('name', 'яд')}», {row['name']}", kind="item", undo=snap.dump(),
                    private_to=ch["owner_id"])
        get_db().commit()
        return a.item_back(ch, ok=f"{row['name']}: яд стёрт.")

    def dry(cid, old, new):
        """Часы мира сдвинулись: простой яд (держится минуту) высох."""
        if old is None or new is None or new <= old:
            return
        for r in get_db().execute("SELECT i.id, i.data FROM items i JOIN characters c ON c.id = i.owner_id WHERE i.owner_kind = 'pc'"
                                  " AND c.campaign_id = ? AND i.data LIKE '%\"poison\"%'", (cid,)).fetchall():
            d = jl(r["data"])
            if isinstance(d.get("poison"), dict) and d["poison"].get("hold"):
                d.pop("poison")
                put_data(r["id"], d)

    a.AFF_CLOCK.append(dry)

    # ---------------- кто как держится против яда ----------------
    def resist(c, spec):
        """Как существо держится: {"dmg": иммунитет к урону, "cond": иммунитет к отравлению, "why": откуда,
        "adv": [причины ▲], "dis": [причины ▼], "bonus": число или None}."""
        out = {"dmg": False, "cond": False, "why": "", "adv": [], "dis": [], "bonus": None}
        ab = spec.get("ab", "con")
        native = spec.get("nat") != "hit"               # яд, а не удар с ног и не паралич когтей
        if native and "poison" in c["defenses"]["imm"]["all"]:
            out["dmg"], out["why"] = True, c["defenses"].get("why", {}).get("poison", "") or "иммунитет к яду"
        for m in c["marks"]:
            if native and "poisoned" in (m.get("ci") or "").split(","):
                out["cond"], out["why"] = True, out["why"] or (m.get("t") or "").split(":")[0]
            if native and m.get("sp") == "protection-from-poison":
                out["adv"].append("Защита от яда")
            if native and m.get("sp") == "antitoxin":
                out["adv"].append("Противоядие")
        if c["kind"] == "pc":
            for line in ((c["calc"] or {}).get("fx") or {}).get("immune") or []:
                if native and re.search(r"\bяд|отравл", str(line), re.I):
                    out["cond"], out["why"] = True, out["why"] or str(line)
            chk = a.check_lookup(c["ch"], f"sv:{ab}")
            if chk:
                out["bonus"] = chk["bonus_n"]
                out["adv"] += [str(x) for x in chk.get("adv") or []]
                out["dis"] += [str(x) for x in chk.get("dis") or []]
                if native:
                    out["adv"] += [n.split(":")[0] if ":" in n else n for n in chk.get("notes") or [] if VS_POISON.search(n)]
        elif c.get("pal") or c.get("sb"):          # НПС отряда и спутник — с аурами героев рядом
            out["bonus"], aura = auras.creature_save((c.get("pal") or {}).get("cid"), c["key"], c.get("sb"), ab)
            out["adv"] += aura["adv"]
        ward = auras.ward(c.get("ch") or c.get("pal"), "poisoned") if native else None
        if ward and ward["sure"]:
            out["cond"], out["why"] = True, out["why"] or ward["name"]
        if c.get("mon"):
            mon = c["mon"]
            if native and re.search(r"отравл", " ".join(map(str, mon.get("cimm") or [])), re.I):
                out["cond"], out["why"] = True, out["why"] or "иммунитет к отравлению"
            if native:
                out["adv"] += [t.get("n", "") for t in mon.get("traits") or [] if VS_POISON.search(t.get("d") or t.get("l") or "")]
        out["adv"], out["dis"] = list(dict.fromkeys(out["adv"])), list(dict.fromkeys(out["dis"]))
        return out

    a.poison_resist = resist

    def immune(res, spec):
        """Яд не подействует вовсе: и урон, и отравление цели нипочём."""
        hurts = bool(spec.get("dice")) and not res["dmg"]
        sickens = bool(spec.get("conds")) and not res["cond"]
        return spec.get("nat") != "hit" and not hurts and not sickens and bool(spec.get("dice") or spec.get("conds"))

    # ---------------- строка яда в окне броска атаки ----------------
    def ammo_pick(owner_id, weapon, d):
        """Боеприпас, который возьмёт выстрел, — тем же правилом, что items_plus.shoot."""
        from turntables.items_plus import ammo_stem
        stem = ammo_stem(weapon["name"], d.get("srd", ""))
        rows = get_db().execute("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND kind = 'ammo' AND qty > 0 ORDER BY id",
                                (owner_id,)).fetchall()
        return next((x for x in rows if stem and stem in x["name"].lower()), None) or (rows[0] if len(rows) == 1 else None)

    def on_source(cid, akey, sel):
        """Яд на том, чем бьют: (предмет с ядом, его данные, яд) или (None, {}, None)."""
        ref = (sel or "").removeprefix("src-weapon=")
        if not akey.startswith("pc:") or not (sel or "").startswith("src-weapon=") or not ref.isdigit():
            return None, {}, None
        w, d = item_row(int(ref))
        if w is None or str(w["owner_id"]) != akey[3:]:
            return None, {}, None
        if "ammunition" in (d.get("props") or []):
            w = ammo_pick(w["owner_id"], w, d)
            if w is None:
                return None, {}, None
            d = jl(w["data"])
        rec = coat_on(d, cid)
        return (w, d, rec) if rec else (None, {}, None)

    def bite_of(cid, akey, sel):
        """Яд в самом ударе существа: разобранная строка статблока или None."""
        i = (sel or "").removeprefix("src-monster=")
        if not (sel or "").startswith("src-monster=") or not i.isdigit():
            return None
        acts = (a.actor_options(akey, cid) or {}).get("monster_actions") or []
        if not 0 < int(i) <= len(acts):
            return None
        spec = P.parse_hit_save(acts[int(i) - 1].get("hint"), acts[int(i) - 1].get("name"))
        return spec if spec and spec.get("nat") != "hit" and not spec.get("ill") else None

    def addon(cid, akey, sel):
        """Строка «После попадания»: яд на клинке героя или яд самого укуса — отмечена сразу, со своим полем."""
        _, _, rec = on_source(cid, akey, sel)
        if rec:
            return [{"id": "poison", "name": rec["name"], "dice": rec.get("dice", ""), "dtype": "яд", "cost": "врагу спасбросок", "ok": True,
                     "why": "", "on": True, "psn": True}]
        spec = bite_of(cid, akey, sel)
        if spec:
            tail = ("при успехе половина" if spec.get("half") else "при успехе ничего") if spec.get("dice") else P.brief(spec)
            return [{"id": "poison", "name": f"Яд, спасбросок {CR_AB[spec['ab']]} Сл {spec['dc']}", "dice": spec.get("dice", ""), "dtype": "яд",
                     "cost": tail + (f"; если цель — {spec['who']}" if spec.get("who") else ""), "ok": True, "why": "", "on": True, "psn": True}]
        return []

    a.poison_addon = addon
    a.poison_note = lambda cid, akey, sel: (on_source(cid, akey, sel)[2] or {}).get("name", "")

    def problems(cid, akey, f):
        """До записи действия: яд отмечен, а выпавшее не вписано."""
        if "poison" not in f.getlist("addon"):
            return []
        shot = get_db().execute("SELECT data FROM attack_rolls WHERE id = ? AND campaign_id = ?", (CR.to_int(f.get("atk_id"), 0) or 0, cid)).fetchone()
        if shot is None or not jl(shot["data"]).get("hit"):
            return []                        # реакция цели превратила попадание в промах — яд ни при чём
        spec = on_source(cid, akey, f.get("src_sel", ""))[2] or bite_of(cid, akey, f.get("src_sel", ""))
        if spec and spec.get("dice") and not (f.get("psn_n") or "").strip().isdigit():
            return [f"Впишите, сколько выпало на яд ({spec['dice']}), или снимите с него отметку."]
        return []

    a.poison_problems = problems

    def spend(cid, akey, a_pub, atk, f, snap, names):
        """Попали отравленным: яд с оружия уходит. Возвращает, что спросить у цели (ask) после записи урона, или None."""
        if "poison" not in f.getlist("addon"):
            return None
        sel = f.get("src_sel", "")
        n = CR.to_int(f.get("psn_n"), 0) or 0
        w, d, rec = on_source(cid, akey, sel)
        if rec is None:
            spec = bite_of(cid, akey, sel)
            return {"spec": spec, "n": max(0, min(999, n)), "by": a_pub, "by_key": akey, "how": "bite"} if spec else None
        snap.item(w["id"])
        left = ""
        if rec.get("hold") and w["kind"] != "ammo":
            if not rec.get("cb"):               # нанесли до боя: минута пошла с первого попадания
                cb = combat_of(cid)
                if cb:
                    d["poison"].update(cb=cb["id"], r=cb["round"])
                    put_data(w["id"], d)
            left = "Простой яд ещё держится, до конца минуты."
        else:
            more = (rec.get("n") or 1) - 1 if w["kind"] == "ammo" else 0
            if more > 0:
                d["poison"]["n"] = more
                left = f"Отравленных осталось: {more}."
            else:
                d.pop("poison", None)
                left = "Яд кончился после этого попадания."
            put_data(w["id"], d)
        names.append(rec["name"])
        return {"spec": P.clean(rec), "n": max(0, min(999, n)), "by": a_pub, "by_key": akey, "how": "blade", "src": w["name"], "left": left}

    a.poison_spend = spend

    # ---------------- ждущие спасброски ----------------
    def ask(cid, tkey, data, snap=None, pub=None, gm=None):
        """Поставить спасбросок цели. Иммунитет — окна нет, строка в лог. Возвращает номер или None."""
        pub, gm = pub if pub is not None else [], gm if gm is not None else []
        c = a.combat_creature(tkey, cid)
        if c is None:
            return None
        spec = data["spec"]
        name = a.combat_public_name(cid, c) or c["name"]
        res = resist(c, spec)
        if immune(res, spec):
            pub.append(f"{spec['name']}: {name} — яд не подействовал.")
            gm.append(f"{c['name']}: {spec['name'].lower()} не действует ({res['why']}).")
            return None
        hp = c["st"].get("hp")
        if hp == 0 and spec.get("dice") and not spec.get("conds"):
            return None                      # уже упал: добавлять урон некому
        pid = get_db().execute("INSERT INTO poison_saves (campaign_id, who, data, created_at) VALUES (?, ?, ?, ?)",
                               (cid, tkey, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        if snap is not None:
            snap._add(f"row:poison_saves:{pid}", None)
        a.bump(cid)
        return pid

    a.poison_ask = ask

    def open_rows(cid):
        return [(r, jl(r["data"])) for r in get_db().execute("SELECT * FROM poison_saves WHERE campaign_id = ? AND status = 'open' ORDER BY id", (cid,))]

    def cond_words(spec):
        return ", ".join(P.COND_NAMES[c] for c in spec.get("conds") or []) + ((" " + P.span(spec.get("mins"))) if spec.get("mins") else "")

    def terms(spec, n, dmg_free=False):
        """Что будет: «провал: 11 урона, успех: 5»."""
        bad, good = [], []
        if spec.get("dice"):
            if n is None:
                bad.append(f"{spec['dice']} урона ядом")
                good.append("половина" if spec.get("half") else "")
            else:
                bad.append(f"{n} урона")
                good.append(f"{n // 2}" if spec.get("half") else "")
        if spec.get("conds"):
            bad.append(cond_words(spec))
        if spec.get("low"):
            bad.append(("при итоге 5 и меньше" if spec.get("low_total") else "на 5 и больше") + f" ещё и {P.COND_NAMES[spec['low']]}")
        if spec.get("note"):
            bad.append(spec["note"])
        good = [g for g in good if g]
        return "Провал: " + ", ".join(bad) + ". " + (f"Успех: {', '.join(good)}." if good else "Успех: ничего.")

    def live(uid, admin, cids):
        """Окна спасброска: за врагов и НПС — Мастеру, за героя — его игроку (Мастеру — по кнопке в бою или на полосе)."""
        out = []
        for r in get_db().execute("SELECT * FROM poison_saves WHERE status = 'open' ORDER BY id").fetchall():
            cid, who = r["campaign_id"], r["who"]
            if cid not in cids:
                continue
            c = a.combat_creature(who, cid)
            if c is None or not admin and c.get("owner") != uid:
                continue
            d = jl(r["data"])
            spec = d["spec"]
            res = resist(c, spec)
            mode = "" if bool(res["adv"]) == bool(res["dis"]) else "adv" if res["adv"] else "dis"
            title = {"blade": f"Яд на клинке: {d.get('by', '')}", "bite": f"Яд: {d.get('by', '')}"}.get(d.get("how"), "Яд")
            out.append({"key": f"pr-psn{r['id']}", "type": "poison", "cid": cid, "name": c["name"], "hero_id": (c.get("ch") or {}).get("id"),
                        "eyebrow": title, "poison": spec["name"] if d.get("how") != "bite" else "", "ab": P.AB_GEN[spec["ab"]], "dc": spec["dc"], "bonus": res["bonus"], "mode": mode,
                        "adv": res["adv"], "dis": res["dis"], "n": d.get("n"), "dice": spec.get("dice", "") if d.get("n") is None else "",
                        "half": bool(spec.get("half")), "text": terms(spec, d.get("n")), "can_enter": a.can_act_key(who, a.get_campaign(cid)),
                        "quiet": bool(admin and c.get("owner")), "url": url_for("poison_answer", pid=r["id"])})
        return out

    a.poison_live = live

    def prompt_rows(cid, by_key):
        """Строки «ждём бросок» в карточке боя: by_key — {ключ участника: (id строки, имя, может ли этот человек вносить)}."""
        out = []
        for r, d in open_rows(cid):
            if r["who"] not in by_key:
                continue
            cbid, name, can = by_key[r["who"]]
            spec = d["spec"]
            out.append({"id": f"psn{r['id']}", "type": "poison", "cb": cbid, "name": name, "can_enter": can,
                        "text": f"{spec['name'].lower()} — спасбросок {P.AB_GEN[spec['ab']]}" + (f" Сл {spec['dc']}" if can else ""),
                        "skip_url": url_for("poison_answer", pid=r["id"])})
        return out

    a.poison_prompt_rows = prompt_rows

    # ---------------- последствия ----------------
    def world_now(cid):
        r = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return r["world_time"] if r else None

    def put_conds(cid, st, ctx, spec, conds, mins, notes, wake=False):
        """Состояния яда. С повтором спасброска — состояние со спасброском в конце (начале) хода; без него — метка со сроком
        по часам мира, вместе с ней уходит и состояние. wake — «пока не ранят»: метку снимает урон (tracker.table_damage)."""
        if not conds:
            return
        name, src = spec["name"], f"psn:{spec.get('id') or 'own'}"
        wt = world_now(cid)
        rounds = mins * 10 if mins and mins * 10 <= 999 else None
        if spec.get("rep"):
            main = conds[-1]
            for c in conds[:-1]:
                M.add(st, "other", f"{name}: {P.COND_NAMES[c]}", src=src, same=False, cnd=c, sp=f"psn-w-{main}", **({"rounds": rounds} if rounds else {}))
                T.add_condition(st, ctx, c, rounds, None, notes)
            T.add_condition(st, ctx, main, rounds, None, notes, {"ab": spec["ab"], "dc": spec["dc"], "when": spec["rep"]})
            if spec.get("note"):
                M.add(st, "other", f"{name}: {spec['note']}", src=src, same=False, sp=f"psn-w-{main}", note=f"{name}: {spec['note']}",
                      **({"rounds": rounds} if rounds else {}))
            return
        kw = {"mins": mins, **({"ends": wt + mins} if wt is not None else {})} if mins else {}
        for c in conds:
            tail = ", пока не ранят или не растолкают" if wake and c == "unconscious" else ""
            extra = {"note": f"{name}: {spec.get('note') or spec['also']}"} if c == conds[0] and (spec.get("note") or spec.get("also")) else {}
            M.add(st, "other", f"{name}: {P.COND_NAMES[c]}{tail}", src=src, same=False, cnd=c, **kw, **extra,
                  **({"sp": "psn-wake"} if tail else {}))
            T.add_condition(st, ctx, c, rounds, None, notes)

    a.poison_conds = put_conds

    def saved(st, cond):
        """Повторный спасбросок удался: вместе с главным состоянием уходят и остальные от того же яда."""
        gone = [m for m in st.get("marks") or [] if m.get("sp") == f"psn-w-{cond}"]
        if gone:
            st["marks"] = [m for m in st["marks"] if m not in gone]
            M.drop_linked(st, gone)

    a.poison_saved = saved

    def strike(cid, tkey, data, ok, n, total, snap, pub, gm, roll=None):
        """Итог спасброска: урон после защит цели, состояния, «повержен». n — выпавшее на кости яда. → {"amount", "words", "pub"}."""
        db, spec = get_db(), data["spec"]
        cb = combat_of(cid)
        if cb:
            snap.combat(cid)
        subj = a.subject_by_key(tkey, cid, snap)
        if not subj:
            return None
        st, ctx, save, is_gm, who, cb_id = subj
        c = a.combat_creature(tkey, cid)
        res = resist(c, spec)
        notes = gm if is_gm else pub
        amount, words, was = 0, [], T.current_hp(st, ctx)
        raw = n if not ok else n // 2 if spec.get("half") else 0
        if spec.get("dice") and raw:
            dt = "poison" if spec.get("nat") != "hit" else ""
            dmg = a.target_damage(cid, tkey, [{"n": raw, "dt": dt, "dts": [dt] if dt else [], "ru": "яд"}], True)
            amount = dmg["total"] if dmg else raw
            if dmg and dmg["changed"]:
                gm.append("Расчёт урона — " + dmg["text"])
            if amount:
                T.mark_hit(st, "m", "poison", "poison", False, "h" if ok else (dmg or {}).get("mod", ""))
                T.apply(st, ctx, a._OpForm(op="damage", n=amount), notes)
            words.append(f"+{amount} урона ядом" if amount else "урон не прошёл")
        if not ok:
            conds = [x for x in spec.get("conds") or [] if not (res["cond"] and x != "prone")]
            low = None if total is None or not spec.get("low") else total <= 5 if spec.get("low_total") else spec["dc"] - total >= 5
            heard = []
            if conds:
                put_conds(cid, st, ctx, spec, conds, spec.get("mins"), heard, wake=bool(spec.get("wake")))
                words.append(cond_words(dict(spec, conds=conds)))
                if low:
                    put_conds(cid, st, ctx, dict(spec, rep="", note="", also=""), [spec["low"]], spec.get("low_mins") or spec.get("mins"), heard,
                              wake=bool(spec.get("wake")))
                    words.append(P.COND_NAMES[spec["low"]])
                elif low is None and spec.get("low"):
                    gm.append(f"{c['name']}: если провал на 5 и больше, ещё и {P.COND_NAMES[spec['low']]} — поставьте сами: итог броска не вписан.")
            elif spec.get("note"):
                words.append(spec["note"])
            notes += T.beyond(heard, ctx.name, conds + ([spec["low"]] if spec.get("low") else []))
        if "fume" in data:
            if a.fume_done(cid, tkey, data, ok, st):
                words.append("яд больше не действует")
        elif not ok and spec.get("rep") == "start" and spec.get("more") and not res["dmg"]:
            a.fume_start(st, spec, spec["name"])      # дым жжёного отура: дальше спасбросок в начале каждого хода
        if spec.get("zero") and was and T.current_hp(st, ctx) == 0 and ctx.is_pc and not st.get("form"):
            st["death"] = {"s": 3, "f": 0}               # «остаётся стабилизированной, но отравленной и парализованной на час»
            put_conds(cid, st, ctx, dict(spec, rep="", note="", also=""), ["poisoned", "paralyzed"], P.HOUR, [])
            words.append("стабилен, на час отравление и паралич")
        if roll is not None or total is not None:
            T.mark_roll(st, "save", roll, ok)
        save()
        down = False
        if cb_id and cb is not None and amount:
            down = a.check_defeat(db, cb, cb_id, st, ctx, amount, {"k": "m", "s": "poison", "t": "poison", "c": False})
            order = a.combat_order(cb["id"])
            turn_cb = order[min(cb["turn"], len(order) - 1)]["id"] if order else None
            ev = a.combat_stat(cid, cb, turn_cb, data.get("by", ""), data.get("by_key", ""), tkey, who, st, ctx, "damage", amount, False, down, "яд",
                               spec["name"])
        else:
            ev = None
        return {"amount": amount, "words": words, "pub": who, "down": down, "ev": ev, "cb_id": cb_id, "is_gm": is_gm}

    a.poison_strike = strike

    @app.route("/poison/<int:pid>", methods=["POST"])
    @a.login_required
    def poison_answer(pid):
        """Ответ на спасбросок от яда: result ok | fail | skip (Мастер убрал), roll и total — выпавшее и итог, dmg — выпавшее на яд."""
        db, f = get_db(), request.form
        db.execute("BEGIN IMMEDIATE")
        r = db.execute("SELECT * FROM poison_saves WHERE id = ?", (pid,)).fetchone()
        if r is None or r["status"] != "open":
            db.commit()
            return {"ok": True, "gone": True}
        cid, key, res, d = r["campaign_id"], r["who"], f.get("result", ""), jl(r["data"])
        c = a.get_campaign(cid)
        if res not in ("ok", "fail", "skip"):
            abort(400)
        if not a.can_act_key(key, c) or res == "skip" and not a.is_admin():
            abort(403)
        snap = a.Snapshot().row("poison_saves", pid)
        spec, pub, gm = d["spec"], [], []
        if res == "skip":
            db.execute("UPDATE poison_saves SET status = 'skipped' WHERE id = ?", (pid,))
            a.bump(cid)
            db.commit()
            return a.combat_back(cid)
        ok = res == "ok"
        n = d.get("n")
        if n is None and spec.get("dice"):
            v = (f.get("dmg") or "").strip()
            if not v.isdigit() and (not ok or spec.get("half")):
                return {"ok": False, "error": f"Впишите, сколько выпало на {spec['dice']}."}, 400
            n = min(999, int(v or 0))
        total = CR.to_int(f.get("total"))
        db.execute("UPDATE poison_saves SET status = 'done' WHERE id = ?", (pid,))
        out = strike(cid, key, d, ok, n or 0, total, snap, pub, gm, f.get("roll"))
        if out is None:
            db.commit()
            return a.combat_back(cid)
        said = ", ".join(w for w in out["words"] if w)
        score = f" ({total})" if total is not None and not out["is_gm"] else ""
        line = f"{spec['name']}: {out['pub']} — " + ("спасбросок пройден" + score + (f", {said}" if said else ", яд не подействовал") if ok
                                                     else (f"спасбросок провален{score}, " if score else "") + (said or "яд подействовал"))
        if out["down"]:
            pub.append(f"{out['pub']} повержен")
        a.pass_turn_if_defeated(cid, snap, pub, gm)
        if not out["down"] and not combat_of(cid):
            fresh = a.combat_creature(key, cid)          # вне боя ходов нет: следующий спасбросок от дыма — сразу
            a.fume_ask(cid, key, {"marks": (fresh or {}).get("marks") or []}, snap, pub, gm)
        hidden = out["cb_id"] in a.hidden_combatants(cid) if out["cb_id"] else False
        by = d.get("by_key", "")
        if d.get("how") == "blade" and by.startswith("pc:") and not hidden:
            hero = a.get_character(int(by[3:]))
            a.hero_notice(cid, hero, "Яд подействовал" if said and (out["amount"] or not ok) else "Яд не подействовал",
                          f"{out['pub']}: {said if said and (out['amount'] or not ok) else 'спасбросок пройден'}.",
                          [(d.get("src", ""), d["left"])] if d.get("left") else [], snap=snap)
        lid = a.log_event(cid, [line] + pub, kind="action", gm_only=hidden, undo=snap.dump())
        if out["ev"]:
            db.execute("UPDATE combat_events SET log_id = ? WHERE id = ?", (lid, out["ev"]))
        if gm:
            a.log_event(cid, gm, kind="info", gm_only=True)
        db.commit()
        return a.combat_back(cid)

    # ---------------- полосы Мастеру: ждём бросок вне боя, «можно добыть яд» ----------------
    def strips(cid):
        out = []
        cb = combat_of(cid)
        fighters = {("en" if r["kind"] == "enemy" else r["kind"]) + f":{r['id'] if r['kind'] == 'enemy' else r['ref_id']}" for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],))} if cb else set()
        for r, d in open_rows(cid):
            if r["who"] in fighters:
                continue                      # в бою это строка в карточке боя
            c = a.combat_creature(r["who"], cid)
            if c is None:
                continue
            spec = d["spec"]
            out.append({"icon": "psn", "title": f"{c['name']}: ждём бросок", "text": f"{spec['name']}, спасбросок {P.AB_GEN[spec['ab']]} Сл {spec['dc']}",
                        "acts": [{"label": "Впишу сам", "prompt": f"psn{r['id']}"},
                                 {"label": "Убрать", "url": url_for("poison_answer", pid=r["id"]), "fields": {"result": "skip"}, "quiet": True}]})
        for hid, _, d in a.gm_hint_rows(cid, "harvest"):
            p = P.BY_ID.get(d.get("p"))
            if not p:
                continue
            heroes = [(ch["id"], ch["name"]) for ch in a.load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL", (cid,)) if ch["status"] == "alive"]
            if not heroes:
                continue
            out.append({"icon": "psn", "title": f"{d.get('name', '')}: можно добыть яд",
                        "text": f"{p['name']}, одна доза. 1к6 минут, проверка Природы Сл {P.HARVEST_DC}. Владение набором отравителя заменяет Природу. Провал на 5 и больше травит самого героя.",
                        "pick": {"name": "hero", "label": "Кто добывает", "items": heroes}, "pick_url": url_for("poison_harvest", hid=hid),
                        "acts": [{"label": "Попросить проверку", "main": True, "url": url_for("poison_harvest", hid=hid)},
                                 {"label": "Не нужно", "url": url_for("gm_hint_dismiss", hid=hid), "quiet": True}]})
        return out

    a.AFF_STRIPS.append(strips)

    # ---------------- добыть яд ----------------
    def after_fight(cid, cb):
        prev_after(cid, cb)
        seen = {}
        for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)).fetchall():
            mon = a.bestiary.get(r["monster"], get_db()) if r["monster"] else None
            pid = P.HARVEST.get(str((mon or {}).get("id") or "")) or P.HARVEST_NAMES.get(((mon or {}).get("name") or r["name"]).lower().rstrip(" 0123456789"))
            if pid and (a.defeated_info(r) is not None or INCAP & set((a.combat_creature(f"en:{r['id']}", cid) or {}).get("conds") or [])):      # мёртвое или недееспособное
                seen.setdefault(pid, (mon or {}).get("name") or r["name"])
        for pid, name in seen.items():
            a.gm_hint(cid, "harvest", {"p": pid, "name": name})

    prev_after, a.items_after_combat = a.items_after_combat, after_fight

    def kit_for_nature(calc):
        """Нет владения Природой, но есть набором отравителя — бонус мастерства всё равно в броске. → сколько добавить."""
        s = next(x for x in calc["skills"] if x["id"] == "nature")
        if s["prof"] or s.get("own") or "tool:poisoners-kit" not in calc["proficiencies"]["owned"]:
            return 0
        return calc["prof_n"] - (calc["prof_n"] // 2 if s["jack"] else 0)      # «Мастер на все руки» уже дал половину

    @app.route("/hint/<int:hid>/harvest", methods=["POST"])
    @a.admin_required
    def poison_harvest(hid):
        """«Попросить проверку»: у героя окно «Природа», итог решает сам сайт (ROLL_HOOKS)."""
        r, d = a.gm_hint_take(hid, "harvest")
        if r is None:
            return {"ok": True, "gone": True}
        cid = r["campaign_id"]
        ch = next((x for x in a.load_characters("c.campaign_id = ?", (cid,)) if str(x["id"]) == request.form.get("hero")), None)
        plus = kit_for_nature(ch["calc"]) if ch else 0
        if ch is None or not ask_roll(a, cid, ch, "skill", "nature", P.HARVEST_DC, f"Добыть яд: {d.get('name', '').lower()}" + (". Владение набором отравителя учтено" if plus else ""),
                                      {"harvest": d.get("p"), "mon": d.get("name", "")}, plus):
            return {"ok": False, "error": "Выберите героя, у которого есть игрок."}, 400
        a.gm_hint_close(hid)
        a.log_event(cid, f"🎲 {ch['name']}: просьба добыть яд, Природа Сл {P.HARVEST_DC}", kind="scene", gm_only=True)
        get_db().commit()
        return a.combat_back(cid)

    def give_flask(cid, ch, p, snap, qty=1):
        """Флакон с ядом герою в инвентарь. Ставит названию действие из списка, чтобы работали «Нанести» и окна."""
        db = get_db()
        same = next((r for r in db.execute("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],))
                     if r["name"] == p["name"] and not jl(r["data"]).get("unid")), None)
        if same:
            snap.item(same["id"])
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (qty, same["id"]))
            return same["id"]
        sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'consumable', ?, 0, ?, ?, ?)",
                         (ch["id"], p["name"], qty, json.dumps(flask_data(p), ensure_ascii=False), sort, a.now())).lastrowid
        snap._add(f"item:{iid}", None)
        return iid

    def flask_data(p):
        return {"psn": p["id"] if p["id"] in P.BY_ID else {k: p[k] for k in P.SPEC_KEYS if k in p}, "effect": f"Яд: Сл {p['dc']}, {P.brief(p)}"[:120],
                "notes": p.get("text", ""), "props": [], "equipped": False, "attuned": False}

    a.poison_give, a.poison_flask_data = give_flask, flask_data

    # ---------------- дозы черты «Отравитель» ----------------
    def potent_rows(chid):
        """Предметы героя с дозами сильнодействующего яда: сделанные чертой или вписанные Мастером под тем же названием."""
        return [r for r in get_db().execute("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ? ORDER BY id", (chid,))
                if jl(r["data"]).get("dose") == POTENT or r["name"].strip().lower() == POTENT_NAME.lower()]

    def potent_problem(ch, mech, opt, st):
        """Почему нанести или изготовить яд нельзя — или ""."""
        if mech.get("dose") and not a.potent_left(ch["id"]):
            return "Доз сильнодействующего яда не осталось. Выберите «Изготовить дозы»: час работы и материалы на 50 зм."
        if mech.get("brew") and opt and opt[0] == "buy" and money.pay(st["coins"], mech["brew"]["price"]) is None:
            return f"На материалы нужно {mech['brew']['price'] // 100} зм, в кошельке столько нет."
        return ""

    def potent_use(ch, mech, opt, st, snap, spends, notes):
        """Нанесли — доза ушла; изготовили — дозы в сумке, монеты потрачены."""
        rows, db = potent_rows(ch["id"]), get_db()
        if mech.get("dose"):
            row = next(r for r in rows if r["qty"] > 0)
            snap.item(row["id"])
            db.execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (row["id"],))
            spends.append(f"доза яда −1, осталось {a.potent_left(ch['id'])}")
            return
        n = int(mech["brew"]["n"])
        if opt and opt[0] == "buy":
            st["coins"] = {**st["coins"], **money.pay(st["coins"], mech["brew"]["price"])}
            spends.append(f"{mech['brew']['price'] // 100} зм")
        if rows:
            snap.item(rows[0]["id"])
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (n, rows[0]["id"]))
        else:
            data = {"dose": POTENT, "effect": "Сл 14 ТЕЛ: 2к8 урона ядом и отравление", "props": [], "equipped": False, "attuned": False,
                    "notes": "Наносится на оружие или боеприпас бонусным действием: «Действие», «Умение», «Отравитель». Держится минуту или до первого попадания."}
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'consumable', ?, 0, ?, ?, ?)",
                             (ch["id"], POTENT_NAME, n, json.dumps(data, ensure_ascii=False), sort, a.now())).lastrowid
            snap._add(f"item:{iid}", None)
        notes.append(f"{ch['name']}: доз сильнодействующего яда +{n}, в сумке {a.potent_left(ch['id'])}.")

    a.potent_left = lambda chid: sum(r["qty"] for r in potent_rows(chid))
    a.potent_problem, a.potent_use = potent_problem, potent_use

    def harvested(cid, meta, total, dc, chid):
        p = P.BY_ID.get((meta or {}).get("harvest"))
        if not p:
            return
        ch, snap = a.get_character(chid), a.Snapshot()
        if total >= P.HARVEST_DC:
            give_flask(cid, ch, p, snap)
            a.hero_notice(cid, ch, "Яд добыт", f"{p['name']}, одна доза.", [("Флакон в сумке", P.KIND_HOW[p["kind"]])], own=True, snap=snap)
            a.log_event(cid, f"{ch['name']}: добыт яд — «{p['name']}», одна доза", kind="item", undo=snap.dump())
            return
        slip = P.HARVEST_DC - total >= 5
        a.hero_notice(cid, ch, "Яд добыть не вышло", "Железа повреждена, яда больше нет." if not slip else "Железа лопнула, яд попал на кожу.", own=True, snap=snap)
        pub, gm = [f"{ch['name']}: яд добыть не вышло"], []
        if slip:
            ask(cid, f"pc:{chid}", {"spec": P.clean(p), "n": None, "by": meta.get("mon", ""), "by_key": "", "how": "harvest"}, snap, pub, gm)
        a.log_event(cid, pub, kind="item", undo=snap.dump())
        if gm:
            a.log_event(cid, gm, kind="info", gm_only=True)

    a.ROLL_HOOKS.append(harvested)


CR_AB = {"str": "СИЛ", "dex": "ЛОВ", "con": "ТЕЛ", "int": "ИНТ", "wis": "МДР", "cha": "ХАР"}
