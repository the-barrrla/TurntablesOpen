"""Предметы: заряды (1.23), неопознанные и проклятые (1.13), боеприпасы и свет (1.36).

- Заряды: «Заряды 7/7», «Восстановление 1к6+1 на рассвете», «Риск разрушения»; заклинание из жезла тратит заряды;
  на рассвете по календарю (или на отдыхе) владелец видит окно «Жезл: впишите, сколько восстановилось (1к6+1)»;
  потрачен последний заряд и есть риск — «Бросьте к20: на 1 предмет разрушается» (у посохов — что сказано в книге).
- «Раз в день» без зарядов («Посох грома и молний»): у каждого свойства своя плашка на карточке вещи — «ещё можно» или «уже было»
  (data["used"]). Отметку снимает рассвет, у «Клинка Ахерона» — сумерки, без календаря — утро после долгого отдыха.
- Неопознанный предмет: видимое название («Странный меч») и «вы не знаете его свойств»; «Опознать заклинанием»,
  «Изучить на коротком отдыхе», «Отпить» — просьба Мастеру; «Открыть свойства» — настоящее название и описание.
  Проклятие скрыто и после опознания; от настройки на проклятый предмет отказаться нельзя до «Снятия проклятия».
- Боеприпасы: выстрел списывает стрелу, после боя — «Подобрать половину боеприпасов (6 из 12)».
- Свет: факел, свеча — час, фонарь — 6 часов на флягу масла; «горит» — отсчёт по календарю, «Факел догорел».

Подключение: install(app_module) из turntables/combat_plus.py.
"""
import json
import re

from flask import abort, g, redirect, request, url_for

from turntables import magic_items, medkit
from turntables import rule_nums as RN

SCHEMA = """
CREATE TABLE IF NOT EXISTS item_prompts (        -- окна предметов у владельца: восстановление зарядов, разрушение, сбор стрел
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    item_id      INTEGER,
    kind         TEXT NOT NULL,                    -- recharge | break | pickup
    data         TEXT NOT NULL DEFAULT '{}',
    status       TEXT NOT NULL DEFAULT 'open',
    created_at   TEXT NOT NULL
);
"""
WHEN = {"dawn": "на рассвете", "long": "на долгом отдыхе", "short": "на коротком отдыхе"}
DAY = {"dawn": 360, "dusk": 1080}          # минута суток: рассвет — 06:00, сумерки — 18:00
# источник света по названию вещи; сколько горит — числа правил кампании (turntables/rule_nums.py: torch_h, candle_h…)
LIGHTS = [("факел", "torch"), ("свеч", "candle"), ("бычий глаз", "bullseye"), ("фонар", "hooded"), ("ламп", "lamp")]
OIL_LIGHTS = ("hooded", "bullseye", "lamp")          # горят на фляге масла, остальные сгорают сами
GUN_STEMS = [("пистоль", "пул"), ("мушкет", "пул"), ("пистолет", "патрон"), ("револьвер", "патрон"), ("винтовк", "патрон"), ("дробовик", "патрон")]
HIDDEN_KEYS = ("true_name", "true_notes", "cursed", "true_srd", "true_effect", "true_psn", "true_img", "true_mid", "true_rarity", "true_abil",
               "true_spell_atk", "true_spell_dc")
VEILED = ("mid", "rarity", "abil", "spell_atk", "spell_dc")      # запись справочника магии и её числа: у неопознанного — у Мастера


def clean_charges(form, data):
    """Поля зарядов из формы предмета."""
    def num(k, lo, hi):
        try:
            return max(lo, min(hi, int(form.get(k) or 0)))
        except ValueError:
            return 0
    mx = num("charges_max", 0, 99)
    data["charges_max"] = mx
    data["charges"] = min(mx, num("charges", 0, 99)) if mx else 0
    rec = " ".join((form.get("recharge") or "").split()).replace("d", "к")[:20]
    data["recharge"] = rec if re.fullmatch(r"(\d*к\d+)?\s*([+−-]\s*\d+)?|\d+", rec or "x") else ""
    data["recharge_when"] = form.get("recharge_when") if form.get("recharge_when") in WHEN else "dawn"
    data["charge_risk"] = bool(form.get("charge_risk"))
    return data


def light_of(name):
    """Что за источник света — ключ чисел — или None."""
    low = (name or "").lower()
    return next((k for stem, k in LIGHTS if stem in low), None)


def light_minutes(name, nums=RN.BOOK):
    """Сколько минут горит; не светит — None."""
    k = light_of(name)
    return max(1, round(nums[k + "_h"] * 60)) if k else None


def ammo_stem(weapon_name, srd=""):
    low = ((weapon_name or "") + " " + (srd or "").replace("-", " ")).lower()
    if "crossbow" in low or "арбалет" in low:
        return "болт"
    if "bow" in low or "лук" in low:
        return "стрел"
    if "sling" in low or "пращ" in low:
        return "пращ"          # «Снаряды для пращи», «Пули для пращи»
    if "blowgun" in low or "духов" in low:
        return "игл"
    return next((ammo for gun, ammo in GUN_STEMS if gun in low), "")


def dawns_between(old, new, at=DAY["dawn"]):
    """Сколько рассветов прошло между двумя моментами календаря (минуты); at — другая минута суток."""
    if old is None or new is None or new <= old:
        return 0
    return (new - at) // 1440 - (old - at) // 1440


def day_turns(old, new):
    """Что наступило между двумя моментами календаря: («dawn», «dusk»), одно из них или ()."""
    return tuple(k for k, at in DAY.items() if dawns_between(old, new, at))


def veil(d):
    """Предмет становится неопознанным: поля VEILED — в true_*, их вернёт unveil."""
    for k in VEILED:
        if d.get(k):
            d["true_" + k] = d.pop(k)
    return d


def public_data(d):
    """Что видит игрок у предмета: у неопознанного — ни настоящего названия, ни свойств; проклятие — никогда."""
    out = {k: v for k, v in (d or {}).items() if k not in HIDDEN_KEYS}
    if d.get("unid"):
        out.update(notes="Вы не знаете его свойств.", effect="", magic=False, magic_bonus=0, srd="", attack_bonus=0, damage_bonus=0,
                   extra_damage="", ac_bonus=0, save_bonus=0)
        out.pop("psn", None)            # неопознанный флакон не выдаёт, что в нём яд
        if d.get("is_psn"):             # набор отравителя сказал своё (turntables/poison_items.py)
            out["notes"] = {"yes": "Это яд. Какой, пока неизвестно.", "fx": f"Это яд, название неизвестно. {d.get('psn_fx', '')}".strip()}.get(d["is_psn"], "Яда здесь нет. Остальных свойств вы не знаете.")
    return out


def install(a):
    app, get_db = a.app, a.get_db
    app.jinja_env.globals["recharge_when_names"] = WHEN
    app.jinja_env.globals["light_minutes"] = light_minutes
    app.jinja_env.globals["item_daily"] = magic_items.daily
    app.jinja_env.globals["item_day_ends"] = magic_items.day_ends

    def item_and_char(iid):
        row = get_db().execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc'", (iid,)).fetchone()
        if row is None:
            abort(404)
        ch = a.get_character(row["owner_id"])
        return row, ch, json.loads(row["data"] or "{}")

    def store(iid, data, **cols):
        sets = ", ".join(["data = ?"] + [f"{k} = ?" for k in cols])
        get_db().execute(f"UPDATE items SET {sets} WHERE id = ?", (json.dumps(data, ensure_ascii=False), *cols.values(), iid))

    def prompt(cid, chid, iid, kind, data, snap=None):
        pid = get_db().execute("INSERT INTO item_prompts (campaign_id, character_id, item_id, kind, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                               (cid, chid, iid, kind, json.dumps(data, ensure_ascii=False), a.now())).lastrowid
        for s in (g.get("clock_snap"), snap):       # окно открыл отдых, сдвиг часов или действие: их отмена его и уберёт
            if s is not None:
                s._add(f"row:item_prompts:{pid}", None)
        a.bump(cid)

    # ---------------- заряды ----------------
    @app.route("/item/<int:iid>/charge", methods=["POST"])
    @a.login_required
    def item_charge(iid):
        row, ch, d = item_and_char(iid)
        if not a.can_edit(ch):
            abort(403)
        delta, qty = request.form.get("d", type=int) or 0, row["qty"]
        a.medkit_show([{"name": row["name"], "qty": qty, "data": d}])       # непочатый набор целителя — 10 из 10
        before = int(d.get("charges") or 0)
        if delta == -1 and before == 1 and qty > 1 and medkit.is_kit(row["name"], d):
            qty = medkit.take(d, qty)                                      # начатый набор кончился — открыт следующий
        else:
            d["charges"] = max(0, min(int(d.get("charges_max") or 0), before + delta))
        snap = a.Snapshot().item(iid)
        store(iid, d, qty=qty)
        a.item_log(ch, f"«{row['name']}»: заряды {before} → {d['charges']}", snap)
        if delta < 0 and d["charges"] == 0 and before > 0 and d.get("charge_risk"):
            prompt(ch["campaign_id"], ch["id"], iid, "break", {"name": row["name"], "risk": magic_items.last_charge_text(d)})
        get_db().commit()
        return a.item_back(ch)

    def day_mark(row, k, on, snap=None):
        """Отметить, что свойство «раз в день» уже было, или снять отметку."""
        d = json.loads(row["data"] or "{}")
        if snap is not None:
            snap.item(row["id"])
        d["used"] = [x for x in d.get("used") or [] if x != k] + ([k] if on else [])
        store(row["id"], d)

    a.item_day_mark = day_mark

    @app.route("/item/<int:iid>/daily", methods=["POST"])
    @a.login_required
    def item_day(iid):
        row, ch, d = item_and_char(iid)
        if not a.can_edit(ch):
            abort(403)
        x = next((x for x in magic_items.daily(d) if x["k"] == request.form.get("k")), None)
        if x is None:
            abort(400)
        snap = a.Snapshot()
        day_mark(row, x["k"], not x["used"], snap)
        a.item_log(ch, f"«{row['name']}»: {x['name']} — " + ("снова можно" if x["used"] else "уже было"), snap)
        get_db().commit()
        return a.item_back(ch)

    def spend_charges(row, n, notes, snap=None):
        """Из «⚡ Действия»: заклинание из жезла и удар посохом тратят заряды. Возвращает строку траты или None (у предмета нет
        зарядов). snap — снимок действия: «Отменить» вернёт заряды и закроет окно последнего заряда."""
        d = json.loads(row["data"] or "{}")
        if not d.get("charges_max"):
            return None
        before = int(d.get("charges") or 0)
        if before < n:
            notes.append(f"«{row['name']}»: зарядов {before}, нужно {n}.")
            return f"«{row['name']}»: зарядов не хватило"
        d["charges"] = before - n
        if snap is not None:
            snap.item(row["id"])
        store(row["id"], d)
        if d["charges"] == 0 and d.get("charge_risk"):
            ch = a.get_character(row["owner_id"])
            risk = magic_items.last_charge_text(d)
            prompt(ch["campaign_id"], ch["id"], row["id"], "break", {"name": row["name"], "risk": risk}, snap)
            notes.append(f"«{row['name']}»: последний заряд. Бросьте к20: {risk}.")
        return f"{row['name']}: заряды −{n} → {d['charges']}/{d['charges_max']}"

    a.item_spend_charges = spend_charges

    def recharge_prompts(cid, chars, when):
        """Отдых, рассвет или сумерки: окна «впишите, сколько восстановилось» у владельцев предметов с зарядами, а отметки
        «раз в день» снимаются сами."""
        for ch in chars:
            for i in a.load_items(ch["id"]):
                d = i["data"]
                if d.get("used") and magic_items.day_ends(d) in when:
                    if g.get("clock_snap") is not None:
                        g.clock_snap.item(i["id"])
                    store(i["id"], dict(d, used=[]))
                if d.get("charges_max") and d.get("recharge") and d.get("recharge_when") in when and int(d.get("charges") or 0) < d["charges_max"]:
                    prompt(cid, ch["id"], i["id"], "recharge", {"name": i["name"], "formula": d["recharge"]})

    a.items_recharge_prompts = recharge_prompts

    # ---------------- окна предметов у владельца ----------------
    def live_for(uid):
        out = []
        for r in get_db().execute("SELECT p.*, ch.owner_id FROM item_prompts p JOIN characters ch ON ch.id = p.character_id"
                                  " WHERE ch.owner_id = ? AND p.status = 'open' ORDER BY p.id", (uid,)):
            d = json.loads(r["data"] or "{}")
            text = {"recharge": f"«{d.get('name')}»: впишите, сколько зарядов восстановилось ({d.get('formula')}).",
                    "break": f"«{d.get('name')}»: потрачен последний заряд. Бросьте к20: {d.get('risk') or 'на 1 предмет разрушается'}.",
                    "pickup": f"После боя можно подобрать половину боеприпасов («{d.get('name')}»): {d.get('half')} из {d.get('spent')}."}[r["kind"]]
            out.append({"key": f"ip-{r['id']}", "type": "itemp", "kind": r["kind"], "text": text, "url": url_for("item_prompt", pid=r["id"])})
        return out

    a.item_prompts_live = live_for

    @app.route("/itemp/<int:pid>", methods=["POST"])
    @a.login_required
    def item_prompt(pid):
        db = get_db()
        r = db.execute("SELECT p.*, ch.owner_id FROM item_prompts p JOIN characters ch ON ch.id = p.character_id WHERE p.id = ?", (pid,)).fetchone()
        if r is None:
            abort(404)
        if not (a.is_admin() or r["owner_id"] == a.current_user()["id"]):
            abort(403)
        if r["status"] != "open":
            return a.combat_back(r["campaign_id"])
        ch = a.get_character(r["character_id"])
        item = db.execute("SELECT * FROM items WHERE id = ?", (r["item_id"],)).fetchone()
        d = json.loads(item["data"] or "{}") if item else {}
        snap = a.Snapshot().item(r["item_id"]) if item else a.Snapshot()
        text = ""
        if request.form.get("action") == "skip":
            text = ""
        elif r["kind"] == "recharge" and item:
            v = max(0, request.form.get("value", type=int) or 0)
            before = int(d.get("charges") or 0)
            d["charges"] = min(int(d.get("charges_max") or 0), before + v)
            store(item["id"], d)
            text = f"«{item['name']}»: восстановилось {v} зарядов → {d['charges']}/{d['charges_max']}"
        elif r["kind"] == "break" and item:
            v = request.form.get("value", type=int)
            if v is None or not 1 <= v <= 20:
                return {"ok": False, "error": "Впишите число от 1 до 20."}, 400
            lost, more = magic_items.last_charge_lost(item["name"], d) if v == 1 else None, magic_items.rule_of(d, magic_items.LAST_CHARGE_20)
            if lost:                    # посох ударов — уже обычный боевой посох, но он у героя в руках
                store(item["id"], lost[1], name=lost[0])
                text = f"«{item['name']}»: выпала 1, {lost[2]}"
            elif v == 1:
                db.execute("DELETE FROM items WHERE id = ?", (item["id"],))
                text = f"«{item['name']}»: выпала 1, предмет рассыпается"
            elif v == 20 and more:
                prompt(r["campaign_id"], ch["id"], item["id"], "recharge", {"name": item["name"], "formula": more}, snap)
                text = f"«{item['name']}»: к20 = 20, заряды возвращаются ({more})"
            else:
                text = f"«{item['name']}»: к20 = {v}, предмет цел"
        elif r["kind"] == "pickup" and item:
            half = int(json.loads(r["data"]).get("half") or 0)
            db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (half, item["id"]))
            text = f"подобраны боеприпасы: «{item['name']}» +{half}"
        db.execute("UPDATE item_prompts SET status = 'done' WHERE id = ?", (pid,))
        if text:
            a.item_log(ch, text, snap)
        else:
            a.bump(r["campaign_id"])
        db.commit()
        return a.combat_back(r["campaign_id"])

    # ---------------- неопознанные и проклятые ----------------
    @app.route("/item/<int:iid>/identify", methods=["POST"])
    @a.login_required
    def item_identify(iid):
        """Игрок просит опознать: заклинанием, на коротком отдыхе или глотком зелья — Мастеру уходит запрос."""
        row, ch, d = item_and_char(iid)
        if not a.can_edit(ch) or not d.get("unid"):
            abort(403)
        how = {"spell": "заклинанием «Опознание»", "rest": "изучает на коротком отдыхе", "sip": "отпивает глоток"}.get(request.form.get("how"), "")
        d["id_request"] = how
        store(iid, d)
        if request.form.get("how") == "sip":
            a.poison_sipped(ch, row, d)
        a.log_event(ch["campaign_id"], f"{ch['name']} опознаёт «{row['name']}»: {how}", kind="info", gm_only=True)
        a.notify_admins(f"{ch['name']} опознаёт «{row['name']}»: {how}", url_for("character_view", cid=ch["id"]) + "#inventory", ch["campaign_id"])
        get_db().commit()
        return a.item_back(ch, ok="Запрос отправлен Мастеру.")

    def unveil(iid, d, name):
        """Предмет опознан: настоящее название, описание и действие. → название."""
        name = d.pop("true_name", None) or name
        d["notes"] = d.pop("true_notes", d.get("notes", ""))
        for k in ("srd", "effect", "psn") + VEILED:
            if d.get("true_" + k) is not None:
                d[k] = d.pop("true_" + k)
        if d.get("true_img"):           # «Настоящая» картинка (turntables/item_pics.py) сменяет «Как выглядит»
            d.update(img=d.pop("true_img"), img_gm=True)
        for k in ("unid", "id_request", "is_psn", "psn_fx", "assayed"):
            d.pop(k, None)
        store(iid, d, name=name)
        return name

    a.item_unveil = unveil

    @app.route("/item/<int:iid>/reveal", methods=["POST"])
    @a.admin_required
    def item_reveal(iid):
        """Мастер: «Открыть свойства» — настоящее название и описание; «Снять проклятие»."""
        row, ch, d = item_and_char(iid)
        snap = a.Snapshot().item(iid)
        if request.form.get("action") == "uncurse":
            d["cursed"] = False
            store(iid, d)
            a.log_event(ch["campaign_id"], f"«{row['name']}» ({ch['name']}): проклятие снято", kind="info", undo=snap.dump())
        else:
            name = unveil(iid, d, row["name"])
            a.log_event(ch["campaign_id"], f"✨ {ch['name']}: «{row['name']}» опознан, это «{name}»", kind="info", undo=snap.dump())
            a.notify_owner(ch, f"✨ Опознано: «{name}»", url_for("character_view", cid=ch["id"]) + "#inventory")
            # опознанный предмет — картой, как находка; подпись под картой говорит, что это опознание
            a.fx_event(ch["campaign_id"], "loot", sub=f"Опознано: {name}", note=f"Опознано ({ch['name']})",
                       **a.loot_card_one([(name, row["kind"], row["qty"] or 1, 0, d)]))
        get_db().commit()
        return redirect(request.referrer or url_for("character_view", cid=ch["id"]) + "#inventory")

    def cursed_lock(row, data):
        """Отказаться от настройки на проклятый предмет нельзя — причина или ''."""
        return "Сначала нужно «Снятие проклятия»" if data.get("cursed") and data.get("attuned") and not a.is_admin() else ""

    a.item_cursed_lock = cursed_lock
    a.item_public_data = public_data

    # ---------------- свет ----------------
    @app.route("/item/<int:iid>/light", methods=["POST"])
    @a.login_required
    def item_light(iid):
        row, ch, d = item_and_char(iid)
        if not a.can_edit(ch):
            abort(403)
        nums = a.campaign_rules(ch["campaign_id"])["nums"]
        mins = light_minutes(row["name"], nums)
        if not mins:
            abort(400)
        wt = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (ch["campaign_id"],)).fetchone()["world_time"]
        snap = a.Snapshot().item(iid).char(ch["id"])
        if d.get("lit"):
            d["lit"] = False
            d.pop("lit_until", None)
            text = f"гасит «{row['name']}»"
        else:
            if light_of(row["name"]) in OIL_LIGHTS:              # фонарь горит на фляге масла
                oil = next((i for i in a.load_items(ch["id"]) if "масл" in i["name"].lower() and i["qty"] > 0), None)
                if oil is None:
                    return a.item_back(ch, "Для фонаря нужна фляга масла.")
                get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (oil["id"],))
            d["lit"] = True
            if wt is not None:
                d["lit_until"] = wt + mins
            text = f"зажигает «{row['name']}» на {RN.num_text(nums[light_of(row['name']) + '_h'])} ч." + ("" if wt is not None else " (календарь не ведётся, погасите сами)")
        store(iid, d)
        a.item_log(ch, text, snap)
        get_db().commit()
        return a.item_back(ch)

    def time_moved(cid, old, new):
        """Часы мира сдвинулись: свет догорает, на рассвете — окна восстановления зарядов."""
        if new is None:
            return
        chars = [ch for ch in a.load_characters("c.campaign_id = ?", (cid,))]
        for ch in chars:
            for i in a.load_items(ch["id"]):
                d = i["data"]
                if d.get("lit") and d.get("lit_until") is not None and new >= d["lit_until"]:
                    d["lit"] = False
                    d.pop("lit_until", None)
                    qty = i["qty"] - 1 if light_of(i["name"]) not in (None, *OIL_LIGHTS) else i["qty"]
                    get_db().execute("UPDATE items SET data = ?, qty = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), max(0, qty), i["id"]))
                    a.notify_owner(ch, f"«{i['name']}» догорел" + ("" if qty == i["qty"] else " (сгорел один)"), url_for("character_view", cid=ch["id"]) + "#inventory")
        if day_turns(old, new):
            recharge_prompts(cid, chars, day_turns(old, new))

    a.world_time_moved = time_moved

    def dawn_passed(cid, old, new):
        """Рассвет в пути: переход по карте двигает часы мимо world_time_moved."""
        if day_turns(old, new):
            recharge_prompts(cid, a.load_characters("c.campaign_id = ?", (cid,)), day_turns(old, new))

    a.items_dawn_passed = dawn_passed

    # ---------------- боеприпасы ----------------
    def shoot(cid, actor_key, src_sel, notes, spends, snap=None):
        """Выстрел из оружия с боеприпасами списывает один; в бою — запоминаем, сколько собрать после.
        snap — снимок для отмены: отравленную стрелу «Отменить» возвращает вместе с ядом (turntables/poisons.py)."""
        if not actor_key.startswith("pc:") or not src_sel.startswith("src-weapon="):
            return
        ref = src_sel.split("=", 1)[1]
        if not ref.isdigit():
            return
        db = get_db()
        w = db.execute("SELECT * FROM items WHERE id = ?", (int(ref),)).fetchone()
        if w is None or "ammunition" not in (json.loads(w["data"] or "{}").get("props") or []):
            return
        stem = ammo_stem(w["name"], json.loads(w["data"] or "{}").get("srd", ""))
        ammo = db.execute("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND kind = 'ammo' AND qty > 0 ORDER BY id",
                          (w["owner_id"],)).fetchall()
        pick = next((x for x in ammo if stem and stem in x["name"].lower()), None) or (ammo[0] if len(ammo) == 1 else None)
        if pick is None:
            notes.append(f"Боеприпасов для «{w['name']}» в инвентаре нет.")
            return
        if snap is not None:
            snap.item(pick["id"])
        db.execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (pick["id"],))
        spends.append(f"{pick['name']} −1")
        if pick["name"].lower().startswith(("пул", "патрон")) and "пращ" not in pick["name"].lower():      # пуля и патрон при выстреле пропадают
            return
        cb, row = a.combat_row_of(cid, actor_key)
        if row:
            ex = json.loads(row["extra"] or "{}")
            spent = ex.setdefault("ammo", {})
            spent[str(pick["id"])] = int(spent.get(str(pick["id"]), 0)) + 1
            db.execute("UPDATE combatants SET extra = ? WHERE id = ?", (json.dumps(ex), row["id"]))

    a.item_shoot = shoot

    def after_combat(cid, cb):
        """Конец боя: «Подобрать половину боеприпасов (6 из 12)» — окно у владельца."""
        for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'pc'", (cb["id"],)).fetchall():
            ex = json.loads(r["extra"] or "{}")
            for iid, n in (ex.get("ammo") or {}).items():
                item = get_db().execute("SELECT name FROM items WHERE id = ?", (int(iid),)).fetchone()
                if item and n // 2:
                    prompt(cid, r["ref_id"], int(iid), "pickup", {"name": item["name"], "spent": n, "half": n // 2})

    a.items_after_combat = after_combat
