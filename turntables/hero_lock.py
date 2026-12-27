"""Согласованный герой: сам игрок в нём ничего не меняет — правку решает Мастер (просьба Мастера, 23.12.2026).

Пока герой черновик, игрок правит его как хочет. Мастер согласовал — лист закрыт: имя, портрет, внешность, личность,
история, класс, раса, числа, вещи «из ниоткуда» и прибавка денег уходят в «На решение» (turntables/rulings.py) и до
«Принять» в листе не появляются. Уровень растёт только через «Повышение» Мастера.

Свободны: свои заметки, подготовка заклинаний (своими правилами: из своего списка и после долгого отдыха), выборы после
отдыха и сама игра с вещами — надеть, снять, выпить, потратить, распаковать, положить в общую добычу, взять из неё,
купить в лавке, заплатить и разменять монеты.

Виды вопросов: edit — правка листа (редактор, «Обновить из LSS», лист для печати), portrait — портрет, item — вещи и
деньги. Все ждут решения (режим b). Правка листа и портрет у героя по одной: новая дополняет прежнюю.
Выключатель — в настройках кампании, «Согласованный герой» (rulings.mode_from, "free"). В учебных кампаниях замка нет:
спрашивать некого.

Подключение: rulings.install зовёт install(app_module, rulings). Проверка — tests/test_hero_lock.py.
"""
import json

from flask import flash, redirect, request, url_for

from turntables import food_rules, inventory

FREE = {"notes"}                    # поля листа, которые игрок правит сам
KINDS = ("edit", "portrait", "item")
LEVEL = ("level", "hp_rolls", "class_path")       # меняются только повышением уровня
PRE = "pend"                        # файлы портретов, которые ещё не принял Мастер
TEXTS = {"age": "Возраст", "backstory": "Своя предыстория", "features": "Умения и особенности", "equipment": "Список снаряжения",
         "spells": "Прочие заклинания", "proficiencies": "Записи о владениях", "languages": "Записи о языках"}
INNER = {"appearance": {"gender": "Пол", "height": "Рост", "weight": "Вес", "eyes": "Глаза", "hair": "Волосы", "skin": "Кожа",
                        "description": "Описание внешности"},
         "personality": {"traits": "Черты характера", "ideals": "Идеалы", "bonds": "Привязанности", "flaws": "Слабости"}}
PREP = ("prepared_ids", "prepared_by")            # подготовку игрок меняет сам, пока правка ждёт: живой лист новее просьбы
BY = {"spells_by": "spell_ids", "prepared_by": "prepared_ids"}      # у мультикласса — то же самое по классам
SHORT = 60                          # текст длиннее показываем целиком под строкой, а не в ней

_A = R = None        # модуль приложения и rulings.py — после install()


# ---------------------------------------------------------------- закрыт ли герой
def on(cid):
    """Включён ли замок в кампании."""
    if not cid:
        return False
    row = _A.get_db().execute("SELECT sandbox_user, rulings_mode FROM campaigns WHERE id = ?", (cid,)).fetchone()
    return bool(row) and row["sandbox_user"] is None and not R.mode_from(row["rulings_mode"])["free"]


def locked(ch):
    """Правит игрок, герой согласован, замок включён — изменения решает Мастер."""
    return R.applies(ch) and on(ch.get("campaign_id"))


def pending(chid, kind):
    """Последний открытый вопрос этого вида (строка rulings) или None."""
    return _A.get_db().execute("SELECT * FROM rulings WHERE character_id = ? AND kind = ? AND mode = 'b' AND status = 'pending'"
                               " ORDER BY id DESC LIMIT 1", (chid, kind)).fetchone()


def waiting(chid):
    """Что из вещей и денег ждёт Мастера — строкой в «Снаряжении» и «Инвентаре»."""
    return [p.get("text", "").removeprefix("Просит вещь: ") for r in _A.get_db().execute(
        "SELECT items FROM rulings WHERE character_id = ? AND kind = 'item' AND status = 'pending' ORDER BY id", (chid,))
        for p in R.jload(r["items"], [])]


def _withdraw(chid, kind):
    _A.get_db().execute("UPDATE rulings SET status = 'withdrawn', decided_at = ?, comment = 'игрок вернул как было'"
                        " WHERE character_id = ? AND kind = ? AND status = 'pending'", (_A.now(), chid, kind))
    R._drop_state()


# ---------------------------------------------------------------- правка листа
def overlay(data, r):
    """Лист вместе с правкой, которая ждёт Мастера: только поля, которых правка касалась."""
    out = dict(data)
    if r is not None:
        was, now = R.jload(r["before"], {}), R.jload(r["after"], {})
        for k in set(was) | set(now):
            if was.get(k) != now.get(k):
                if k in PREP and data.get(k) != was.get(k):
                    continue
                if k in now:
                    out[k] = now[k]
                else:
                    out.pop(k, None)
    return out


def sheet(ch, data, name=None, place="Правка листа", items=(), editor=False):
    """Правка листа игроком: своё (FREE) — сразу, остальное — Мастеру. → "sent" | "same" | "free".
    editor — форма открывалась уже с прежней правкой, поэтому заменяет её; иначе новая правка ложится поверх прежней."""
    db, name = _A.get_db(), name or ch["name"]
    raw, cur, data = dict(ch["data"]), _A.clean_character_data(ch["data"]), dict(data)
    free = {k: data.get(k) for k in FREE if k in data and data.get(k) != cur.get(k)}
    if free:
        raw.update(free)
        db.execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?",
                   (json.dumps(raw, ensure_ascii=False), _A.now(), _A.current_user()["id"], ch["id"]))
    old = pending(ch["id"], "edit")
    after = dict(raw) if editor else overlay(raw, old)
    if not editor and old is not None and name == ch["name"]:
        name = old["name_after"] or name
    moved = False
    for k in set(cur) | set(data):
        if k in FREE or k in LEVEL or data.get(k) == cur.get(k):
            continue
        moved = True
        if k in data:
            after[k] = data[k]
        else:
            after.pop(k, None)
    if not moved and name == ch["name"]:
        if editor and old is not None:
            _withdraw(ch["id"], "edit")
        return "free" if free else "same"
    R.submit(ch, list(items), "edit", place, "b", raw, after, ch["name"], name)
    return "sent"


def shown(ch):
    """Лист, каким его показывает окно правки: у согласованного героя — вместе с правкой, которая ждёт Мастера."""
    return overlay(ch["data"], pending(ch["id"], "edit")) if locked(ch) else ch["data"]


def window(ch, change):
    """Правка из окна, которое открывалось уже с прежней правкой (лист для печати): change(data) вносит новое.
    Новая просьба заменяет прежнюю целиком: её поля, имя и замечания переходят в новую, а поле, которое вернули как на
    листе, из просьбы уходит. → "sent" | "same" (нового нет) | "back" (вернули всё: просьба отозвана) | "free"."""
    old = pending(ch["id"], "edit")
    data = overlay(ch["data"], old)
    was = _A.clean_character_data(data)
    change(data)
    data = _A.clean_character_data(data)
    if data == was:
        return "same"
    said = sheet(ch, data, name=old["name_after"] if old is not None else None,
                 items=R.jload(old["items"], []) if old is not None else (), editor=True)
    return "back" if old is not None and said == "same" else said


def from_editor(ch, data, name, items):
    """Сохранение в редакторе героя: лист, а вместе с ним портрет из той же формы."""
    did = {sheet(ch, data, name, items=items, editor=True)}
    form, file = request.form, request.files.get("portrait")
    new, err = {}, None
    if file and file.filename:
        new, err = upload(ch, file, _A.crop_from_form(form))
    elif form.get("portrait_delete") and ch["portrait"]:
        new = {"delete": True}
    mask = form.get("portrait_mask", "")
    if mask.lstrip("-").isdigit() and _A.portrait_mask_ok(int(mask)) and int(mask) != ch["portrait_mask"] and (new or ch["portrait"]) and not new.get("delete"):
        new = dict(new or {}, mask=int(mask))
    if new:
        portrait(ch, new)
        did.add("sent")
    _A.get_db().commit()
    if err:
        flash("Портрет не отправлен: " + err, "error")
    if "sent" in did:
        flash("Отправлено Мастеру. В листе это появится, когда он примет." + (" Заметки сохранены сразу." if "free" in did else ""), "ok")
        return redirect(url_for("character_view", cid=ch["id"]) + "#rulings")
    flash("Заметки сохранены." if "free" in did else "Вы ничего не изменили.", "ok")
    return redirect(url_for("character_view", cid=ch["id"]))


# ---------------------------------------------------------------- портрет
def upload(ch, file, crop):
    """Новый кадр: из файла или из уже принятого портрета. → (часть вопроса, ошибка)."""
    name, err = _A.render_portrait(ch["id"], file, ch["portrait"], PRE, crop)
    return ({"name": name, "crop": ",".join(f"{v:.5f}" for v in crop) if crop else ""} if name else None), err


def portrait(ch, new):
    """Вопрос о портрете: файл, кадр, форма края или удаление. Новое дополняет ещё не решённое."""
    old = pending(ch["id"], "portrait")
    have = R.jload(old["after"], {}) if old is not None else {}
    if have.get("name") and (new.get("name") or new.get("delete")):
        _A.remove_portrait_file(have["name"])
        have = {k: v for k, v in have.items() if k == "mask"}
    now = {"delete": True} if new.get("delete") else {**{k: v for k, v in have.items() if k != "delete"}, **new}
    text = "Удалить портрет" if now.get("delete") else "Новый портрет" if now.get("name") else "Другая форма края у портрета"
    R.submit(ch, [{"text": text}], "portrait", "Портрет", "b", {"name": ch["portrait"], "mask": ch["portrait_mask"]}, now)


def file_owner(name):
    """Герой, к которому относится ещё не принятый портрет (или None): такой файл видят только он и Мастер."""
    if not name.startswith(PRE):
        return None
    n = name[len(PRE):].partition("-")[0]
    return int(n) if n.isdigit() else 0


def _put_portrait(ch, now):
    db, old = _A.get_db(), ch["portrait"]
    if now.get("delete"):
        db.execute("UPDATE characters SET portrait = '', portrait_mask = -1 WHERE id = ?", (ch["id"],))
        _A.remove_portrait_file(old)
        return "портрет удалён"
    if now.get("name"):
        db.execute("UPDATE characters SET portrait = ?, portrait_crop = ? WHERE id = ?", (now["name"], now.get("crop", ""), ch["id"]))
        _A.remove_portrait_file(old)
    if "mask" in now:
        db.execute("UPDATE characters SET portrait_mask = ? WHERE id = ?", (now["mask"], ch["id"]))
    return "портрет обновлён"


# ---------------------------------------------------------------- вещи и деньги
def worth(coins):
    return sum((coins.get(k) or 0) * v for k, v in _A.COIN_VALUE.items())


def coins_text(delta):
    return ", ".join(f"{'+' if delta[k] > 0 else '−'}{abs(delta[k])} {label}" for k, label in _A.COINS if delta.get(k))


def _times(name, n):
    return f"«{name}»" + (f" ×{n}" if n != 1 else "")


def food_text(x):
    """Сытость вещи словами: «сытость 6, хранится 5 дней»; не еда — ""."""
    f = food_rules.food_of(x["name"], x.get("data"), inventory.GEAR)
    return f"сытость {f['pts']}, " + (f"хранится {food_rules.days_text(f['days'])}" if f["days"] else "не портится") if f else ""


def op_text(op):
    what = op["op"]
    if what == "add":
        own = food_text(op) if isinstance((op.get("data") or {}).get("food"), dict) else ""       # своя сытость — Мастеру на глаза
        return "Просит вещь: " + _times(op["name"], op["qty"]) + (f", {own}" if own else "")
    if what == "delete":
        return f"Убрать вещь: «{op['name']}»"
    if what == "qty":
        return f"Ещё {op['delta']} шт.: «{op['name']}»"
    if what == "coins":
        return "Деньги: " + coins_text(op["delta"])
    was, now = op["was"], op["now"]
    bits = [f"название «{was['name']}» → «{now['name']}»"] if was["name"] != now["name"] else []
    bits += [f"количество {was['qty']} → {now['qty']}"] if was["qty"] != now["qty"] else []
    bits += [f"вес {inventory.weight_text(was['weight'])} → {inventory.weight_text(now['weight'])} фнт."] if was["weight"] != now["weight"] else []
    a, b = (inventory.summary({"kind": x["kind"], "data": x["data"], "name": x["name"]}) or "—" for x in (was, now))
    bits += [f"свойства: {a} → {b}"] if a != b else []
    a, b = food_text(was), food_text(now)
    bits += [f"еда: {a or 'не еда'} → {b or 'не еда'}"] if a != b else []
    if b and a == b and any(was["data"].get(k) != now["data"].get(k) for k in ("made", "made_d")):
        bits.append("сколько дней прошло с приготовления")
    note = {k: (x["data"].get("notes") or "").strip() for k, x in (("was", was), ("now", now))}
    bits += [f"описание «{note['now'][:120]}»" if note["now"] else "описание убрано"] if note["was"] != note["now"] else []
    return f"Изменить «{was['name']}»: " + ("; ".join(bits) or "картинка или свойства")


def ask(ch, ops):
    """Просьба о вещах и деньгах. Повторное «ещё одну» складывается с прежней просьбой, деньги её заменяют."""
    db = _A.get_db()
    if len(ops) == 1 and ops[0]["op"] in ("qty", "coins"):
        for r in db.execute("SELECT * FROM rulings WHERE character_id = ? AND kind = 'item' AND status = 'pending'", (ch["id"],)).fetchall():
            old = R.jload(r["after"], [])
            if len(old) == 1 and old[0]["op"] == ops[0]["op"] and old[0].get("iid") == ops[0].get("iid"):
                if ops[0]["op"] == "qty":
                    ops = [dict(ops[0], delta=ops[0]["delta"] + old[0]["delta"])]
                db.execute("UPDATE rulings SET status = 'withdrawn', decided_at = ?, comment = 'заменено новой просьбой' WHERE id = ?", (_A.now(), r["id"]))
    R.submit(ch, [{"text": op_text(o)} for o in ops], "item", "Вещи и деньги", "b", [], ops)
    db.commit()
    return "Отправлено Мастеру: " + "; ".join(op_text(o)[:1].lower() + op_text(o)[1:] for o in ops)[:300] + ". Появится, когда он примет."


def snapshot_of(row):
    return {"name": row["name"], "kind": row["kind"], "qty": row["qty"], "weight": row["weight"], "data": json.loads(row["data"] or "{}")}


def coins_ask(ch, before, after):
    """Игрок правит кошелёк. Заплатил или разменял — сам; денег стало больше — вопрос Мастеру. → текст или None."""
    if not locked(ch) or worth(after) <= worth(before):
        return None
    delta = {k: (after.get(k) or 0) - (before.get(k) or 0) for k, _ in _A.COINS}
    return ask(ch, [{"op": "coins", "delta": {k: v for k, v in delta.items() if v}}])


def _do(ch, op, snap):
    """Мастер принял: выполнить одну просьбу. → что сделано или причина, почему уже нельзя."""
    db, what = _A.get_db(), op["op"]
    if what == "coins":
        st = _A.load_char_state(ch["id"])
        have = dict(st.get("coins") or {})
        st["coins"] = {**have, **{k: max(0, (have.get(k) or 0) + v) for k, v in op["delta"].items()}}
        _A.save_char_state(ch["id"], st)
        return "деньги: " + coins_text(op["delta"])
    if what == "add":
        if op.get("unpack"):
            _A.pack_add_unpacked(ch, op["qty"], op["data"])
            return ""                     # распаковка пишет в лог сама
        sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                         " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                         (ch["id"], op["name"], op["kind"], op["qty"], op["weight"], json.dumps(op["data"], ensure_ascii=False), sort, _A.now())).lastrowid
        snap._add(f"item:{iid}", None)
        return "в инвентарь добавлено " + _times(op["name"], op["qty"])
    row = db.execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?", (op["iid"], ch["id"])).fetchone()
    if row is None:
        return f"!«{op.get('name') or op['was']['name']}» у героя уже нет"
    snap.item(row["id"])
    if what == "delete":
        db.execute("DELETE FROM items WHERE id = ?", (row["id"],))
        return f"из инвентаря убрано «{row['name']}»"
    if what == "qty":
        db.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (op["delta"], row["id"]))
        return f"«{row['name']}» +{op['delta']} → {row['qty'] + op['delta']}"
    now, live = op["now"], json.loads(row["data"] or "{}")
    data = dict(now["data"], **{k: live[k] for k in ("equipped", "attuned", "charges", "used", "lit", "lit_until") if k in live})
    qty = row["qty"] + now["qty"] - op["was"]["qty"]          # пока ждали, вещь могли потратить
    db.execute("UPDATE items SET name = ?, kind = ?, qty = ?, weight = ?, data = ? WHERE id = ?",
               (now["name"], now["kind"], max(0, qty), now["weight"], json.dumps(data, ensure_ascii=False), row["id"]))
    return f"изменён предмет «{now['name']}»"


# ---------------------------------------------------------------- для rulings.py
def accept(r, ch):
    """«Принять» портрет или вещи. → хвост сообщения."""
    now = R.jload(r["after"], {})
    if r["kind"] == "portrait":
        _put_portrait(ch, now)
        return " Портрет обновлён."
    snap = _A.Snapshot().char(ch["id"])
    said = [_do(ch, op, snap) for op in now]
    done, lost = [t for t in said if t and t[0] != "!"], [t[1:] for t in said if t[:1] == "!"]
    if done:
        _A.item_log(ch, "; ".join(done), snap)
    _A.save_char_state(ch["id"], _A.load_char_state(ch["id"]))
    return (" Готово." if len(lost) < len(said) else "") + (" Не вышло: " + "; ".join(lost) + "." if lost else "")


def drop(r):
    """Вопрос отклонён или отозван: непринятый файл портрета больше не нужен."""
    if r["kind"] == "portrait":
        _A.remove_portrait_file(R.jload(r["after"], {}).get("name") or "")


def lines(before, after):
    """«Было → стало» для правки листа: [{"t": строка, "was", "now": полные тексты длинных полей}]."""
    out = []
    for t in R.changes(before, after, 40):          # «+ …; − …» — словами; пустое число — «по расчёту»
        t = t.replace(": + ", ": добавлено ", 1).replace(": − ", ": убрано ", 1).replace("; − ", "; убрано ", 1)
        out.append({"t": t.replace("—", "по расчёту") if t.startswith(("Максимум хитов", "КД")) else t})

    def add(label, a, b):
        a, b = str(a or "").strip(), str(b or "").strip()
        if a == b:
            return
        if len(a) > SHORT or len(b) > SHORT or "\n" in a + b:
            out.append({"t": f"{label}: " + ("новый текст" if not a else "текст убран" if not b else "текст изменён"), "was": a, "now": b})
        else:
            out.append({"t": f"{label}: {a or '—'} → {b or '—'}"})
    for k, label in TEXTS.items():
        add(label, before.get(k), after.get(k))
    for by, flat in BY.items():                     # то же заклинание, но от другого класса: общий список не изменился
        if set(before.get(flat) or []) == set(after.get(flat) or []):
            a, b = before.get(by) or {}, after.get(by) or {}
            for c in dict.fromkeys([*a, *b]):
                plus, minus = [[R._name(flat, i) for i in x.get(c) or [] if i not in (y.get(c) or [])] for x, y in ((b, a), (a, b))]
                if plus or minus:
                    out.append({"t": f"{R.LABELS[flat]} ({R._name('class', c).lower()}): " + "; ".join(
                        [w + ", ".join(v) for w, v in (("добавлено ", plus), ("убрано ", minus)) if v])})
    own = {x: (y.get("own_nums") if isinstance(y.get("own_nums"), dict) else {}) for x, y in (("a", before), ("b", after))}
    for k, spec in _A.dnd_data.OWN_NUMS.items():
        add("Своё число, " + spec[0].lower(), own["a"].get(k), own["b"].get(k))
    for k, parts in INNER.items():
        a, b = (x.get(k) if isinstance(x.get(k), dict) else {} for x in (before, after))
        for p, label in parts.items():
            add(label, a.get(p), b.get(p))
    return out


def describe(r, d):
    """Дополняет rulings.view: строки изменений и картинки портрета."""
    before, after = R.jload(r["before"], {}), R.jload(r["after"], {})
    if r["kind"] == "edit":
        rows = lines(before, after)
        if r["name_after"] and r["name_before"] != r["name_after"]:
            rows.insert(0, {"t": f"Имя: {r['name_before']} → {r['name_after']}"})
        d["rows"], d["changes"] = rows, []
        d["head"] = [x["t"] for x in rows]
    else:
        d["changes"], d["head"] = [], d["texts"]
        if r["kind"] == "portrait":
            d["pics"] = {"was": before.get("name") or "", "was_mask": before.get("mask", -1), "now": after.get("name") or ("" if after.get("delete") else before.get("name") or ""),
                         "now_mask": after.get("mask", before.get("mask", -1)), "delete": bool(after.get("delete"))}
    return d


def install(a, rulings):
    global _A, R
    _A, R = a, rulings
    R.QUIET.update(TEXTS, {"own_nums"})                 # эти поля показывают lines(): с полным текстом
    for k, label in {"race_ability_variant": "Как делится бонус расы", "own_nums": "Свои числа", "appearance": "Внешность", "personality": "Личность",
                     **TEXTS, **{by: R.LABELS[flat] for by, flat in BY.items()}}.items():
        R.LABELS.setdefault(k, label)                   # для «Не применено (лист с тех пор менялся): …»
    a.app.jinja_env.globals.update(hero_locked=locked, hero_waiting=waiting)
