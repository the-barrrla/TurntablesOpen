"""Правка прямо на печатном листе: щёлкнул по строке — открылось окно (static/print-edit.js, templates/character_print.html).

Два рода правок, и окно всегда говорит, какая из них:
  у всех — тексты справочника (умения, заклинания, вещи): поправил в одном листе — изменилось на всём сайте. Умения и
    заклинания открывают общее окно карандаша (/brief), вещи — это окно; правит только Мастер;
  у этого героя — личность, предыстория, свои языки и строки, количество вещей, монеты, «не печатать»: владелец и Мастер.
Числа сайт считает сам, поэтому щелчок по ним ведёт в нужный раздел редактора героя.

Окно описывает сервер: /character/<id>/print/edit?what=<вид>[:<что>] → {title, where, fields, note, links, remove}.
Поле: {id, label, type: text | area | number | list | check, value, limit}. POST — те же id, только изменённые.
Подключение: install(app_module) в app.py после lss_skills и full_texts.
"""
import json
import sys

from turntables import full_texts as FT
from turntables import hero_lock
from turntables import homebrew as HB
from turntables import inventory as I
from turntables import lss_skills

HERO = "Изменится только у этого героя."
PERS = (("traits", "Черты характера"), ("ideals", "Идеалы"), ("bonds", "Привязанности"), ("flaws", "Слабости"))
LIMITS = {"pers": 2400, "languages": 2400, "backstory": 30000}
# щелчок по числу: (заголовок, раздел редактора героя, что сказать)
NUMBERS = {
    "about": ("Имя, класс, раса и предыстория", "class", "Их выбирают в редакторе героя: от них зависят умения и числа."),
    "abil": ("Характеристики", "abilities", "Модификаторы сайт считает сам. Менять нужно сами характеристики."),
    "prof": ("Спасброски, навыки и владения", "prof", "Бонусы сайт считает сам: из характеристик, владений и бонуса мастерства."),
    "fight": ("КД, инициатива, скорость и хиты", "own", "Их считает сайт: из характеристик, класса и надетых вещей. Своё число можно вписать в редакторе."),
    "attack": ("Атаки", "", "Атаки складываются из оружия героя. Измените оружие — изменится и строка."),
}


def _area(fid, label, value, limit):
    return {"id": fid, "label": label, "type": "area", "value": value or "", "limit": limit}


def _num(fid, label, value, top):
    return {"id": fid, "label": label, "type": "number", "value": value, "limit": top}


def _int(value, top):
    s = str(value or "").strip()
    return min(top, int(s)) if s.isascii() and s.isdigit() else None


SENT = "Отправлено Мастеру: на листе появится, когда он примет."
BACK = "Просьба отозвана: на листе всё как было."
# согласованный герой: о том, что правку решает Мастер, окно говорит до «Сохранить»
ASK = "Правку решает Мастер: на листе она появится, когда он примет."
WAITS = " В полях — то, что уже ждёт его решения."


def install(a):
    app, get_db = a.app, a.get_db
    from flask import abort, jsonify, request, url_for

    def edit_link(ch, sec, text="Открыть в редакторе героя"):
        return {"href": url_for("character_edit", cid=ch["id"]) + (f"#sec-{sec}" if sec else ""), "text": text}

    def save_sheet(ch, change):
        """Личное героя — как в редакторе: версия листа, уведомление владельцу, черновик игрока ждёт согласования заново."""
        db = get_db()
        if hero_lock.locked(ch):          # согласованный герой: правка уходит Мастеру — вместе с той, что уже ждёт
            said = hero_lock.window(ch, change)
            db.commit()
            return SENT if said == "sent" else BACK if said == "back" else None
        data = json.loads(db.execute("SELECT data FROM characters WHERE id = ?", (ch["id"],)).fetchone()["data"] or "{}")
        change(data)
        blob = json.dumps(data, ensure_ascii=False)
        db.execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?", (blob, a.now(), a.current_user()["id"], ch["id"]))
        if not a.is_admin() and ch["approval"] == "pending":
            db.execute("UPDATE characters SET approval = 'draft' WHERE id = ?", (ch["id"],))
        a.notify_owner(ch, f"{ch['name']}: изменён лист персонажа", url_for("character_view", cid=ch["id"]))
        a.add_character_revision(db, ch["id"], ch["name"], ch["campaign_id"], ch["owner_id"], blob)
        db.commit()

    def sheet_note(ch, keys):
        """Подпись окна, которое правит сам лист: у согласованного героя — что решает Мастер и что в полях уже ждёт."""
        if not hero_lock.locked(ch):
            return HERO
        live, now = ch["data"], hero_lock.shown(ch)
        return ASK + (WAITS if any(live.get(k) != now.get(k) for k in keys) else "")

    # ---------- личное ----------
    def story(ch, _arg):
        d = hero_lock.shown(ch)
        pers = d.get("personality") or {}
        view = {"title": "Личность и предыстория", "note": sheet_note(ch, ("personality", "backstory")),
                "fields": [_area(k, label, pers.get(k), LIMITS["pers"]) for k, label in PERS]
                + [_area("backstory", "Предыстория", d.get("backstory"), LIMITS["backstory"])],
                "links": [edit_link(ch, "appearance", "Внешность — в редакторе героя")]}

        def save(new):
            def change(data):
                was = data.get("personality") if isinstance(data.get("personality"), dict) else {}
                data["personality"] = dict(was, **{k: new[k].strip()[:LIMITS["pers"]] for k, _ in PERS if k in new})
                if "backstory" in new:
                    data["backstory"] = new["backstory"].strip()[:LIMITS["backstory"]]
            return save_sheet(ch, change)
        return view, save

    def lang(ch, _arg):
        view = {"title": "Ещё языки", "note": sheet_note(ch, ("languages",)),
                "fields": [_area("languages", "Запись о языках", hero_lock.shown(ch).get("languages"), LIMITS["languages"])],
                "links": [edit_link(ch, "prof", "Остальные владения — в редакторе героя")]}
        return view, lambda new: save_sheet(ch, lambda data: data.update(languages=new.get("languages", "").strip()[:LIMITS["languages"]]))

    def own(ch, _arg):
        picks = lss_skills.load_picks(get_db(), ch["id"])
        view = {"title": "Свои строки", "where": "Раздел «Ещё» в умениях", "note": HERO + " Каждая строка — отдельная запись, попадёт и в файл для LSS.",
                "fields": [_area("own", "Строки", picks["own"], lss_skills.OWN_LIMIT)]}
        return view, lambda new: lss_skills.save_picks(get_db(), ch["id"], dict(picks, own=new.get("own", "")))

    def coins(ch, _arg):
        have = a.load_char_state(ch["id"]).get("coins", {})
        view = {"title": "Монеты", "note": "Потратить можно сразу, прибавку решает Мастер." if hero_lock.locked(ch) else HERO, "row": True,
                "fields": [_num(k, label, have.get(k, 0), 10**7) for k, label in a.COINS]}

        def save(new):
            snap, st = a.Snapshot().char(ch["id"]), a.load_char_state(ch["id"])
            was = dict(st.get("coins", {}))
            now = dict(was, **{k: _int(new[k], 10**7) for k, _ in a.COINS if k in new and _int(new[k], 10**7) is not None})
            asked = hero_lock.coins_ask(ch, was, now)
            if asked:
                return SENT
            diff = [f"{label} {'+' if now[k] > was.get(k, 0) else '−'}{abs(now[k] - was.get(k, 0))}" for k, label in a.COINS if now.get(k, 0) != was.get(k, 0)]
            if diff:
                st["coins"] = now
                a.save_char_state(ch["id"], st)
                a.item_log(ch, "деньги: " + ", ".join(diff) + " → " + ", ".join(f"{now[k]} {label}" for k, label in a.COINS if now.get(k)), snap)
                get_db().commit()
        return view, save

    # ---------- умения ----------
    def skill_rows(ch):
        return [r for g in lss_skills.marked(lss_skills.groups(ch, a.class_passport(ch)), lss_skills.load_picks(get_db(), ch["id"])) for r in g["rows"]]

    def skill(ch, rid):
        row = next((r for r in skill_rows(ch) if r["id"] == rid), None) or abort(404)
        return {"title": row["name"], "text": row["text"], "note": "Текст умения правит Мастер.", "fields": [], "skip": rid}, None

    def skip(ch, rid, on):
        """«Не печатать» и обратно: тот же выбор, что на странице «Умения», — действует и в файле для LSS."""
        row = next((r for r in skill_rows(ch) if r["id"] == rid), None) or abort(404)
        picks = lss_skills.load_picks(get_db(), ch["id"])
        for k in ("on", "off"):
            picks[k] = [x for x in picks[k] if x != rid]
        if on != (not row["service"]):          # служебные строки сняты сами, их включают; остальные — наоборот
            picks["on" if on else "off"].append(rid)
        lss_skills.save_picks(get_db(), ch["id"], picks)

    # ---------- вещи ----------
    def item(ch, iid):
        if not iid.isascii() or not iid.isdigit():
            abort(404)
        row, _owner = a.get_item(int(iid))
        if row["owner_id"] != ch["id"]:
            abort(404)
        data = json.loads(row["data"] or "{}")
        view = {"title": row["name"], "remove": "Убрать у героя", "fields": [],
                "links": [{"href": url_for("character_view", cid=ch["id"]) + "#inventory", "text": "Все свойства — в листе героя"}]}
        if a.book_locked(data):
            view["note"] = "Название и вес книги — от самой книги: её правят в «Книгах»."
            return view, None
        qty = _num("qty", "Количество у героя", row["qty"], 9999)
        if data.get("unid") and not a.is_admin():
            view.update(note="Предмет не опознан: его свойства знает Мастер.", fields=[qty])
            rec = None
        else:
            rec = FT.item_ref(data) if a.is_admin() else None
            same = bool(rec) and rec["name"] == row["name"]
            notes = data.get("notes") or ""
            mine = bool(rec) and bool(notes) and notes != FT.item_note(rec)         # заметка именно этого героя, не описание вещи
            name = {"id": "name", "label": "Название" if same or not rec else "Название у этого героя", "type": "text", "value": row["name"], "limit": 100}
            view["fields"] = [name, qty]
            if rec:
                view["fields"].insert(1, _area("desc", "Описание", rec.get("desc"), 4000))
                view["where"] = "Вещь из справочника"
                view["note"] = ("Название и описание изменятся" if same else "Описание изменится") + " на всём сайте: в справочнике, у всех героев и в лавках."
            else:
                view["note"] = "Уменьшить количество можно сразу, остальное решает Мастер." if hero_lock.locked(ch) \
                    else HERO + (" Этой вещи нет в справочнике." if a.is_admin() else "")
            if mine or not rec:
                view["fields"].insert(-1, _area("notes", "Заметка у этого героя" if rec else "Описание", notes, 1000))

        def save(new):
            db, uid = get_db(), a.current_user()["id"]
            title = " ".join(new.get("name", row["name"]).split())[:100]
            if not title:
                return "Впишите название."
            shared = {"desc": new["desc"]} if rec and "desc" in new else {}
            if rec and same and title != row["name"]:
                shared["name"] = title
            if shared:
                err = FT.save_item(db, rec["id"], shared, uid)
                if err:
                    return err
            now = json.loads(db.execute("SELECT data FROM items WHERE id = ?", (row["id"],)).fetchone()["data"] or "{}")       # описание могло уже разойтись по вещам
            if "notes" in new:
                now["notes"] = new["notes"].strip()[:1200]
            n = _int(new["qty"], 9999) if "qty" in new else None
            n = row["qty"] if n is None else n
            if hero_lock.locked(ch):
                old = hero_lock.snapshot_of(row)
                if n < old["qty"] and (title, now) == (row["name"], data):
                    pass                  # потратить можно самому
                elif (title, n, now) != (row["name"], row["qty"], data):
                    hero_lock.ask(ch, [{"op": "edit", "iid": row["id"], "was": old, "now": dict(old, name=title, qty=n, data=now)}])
                    return SENT
            if (title, n, now) != (row["name"], row["qty"], data):
                snap = a.Snapshot().item(row["id"]).char(ch["id"])
                db.execute("UPDATE items SET name = ?, qty = ?, data = ? WHERE id = ?", (title, n, json.dumps(now, ensure_ascii=False), row["id"]))
                a.item_log(ch, f"«{title}»: количество {row['qty']} → {n}" if n != row["qty"] else f"изменён предмет «{title}»", snap)
                a.save_char_state(ch["id"], a.load_char_state(ch["id"]))
            db.commit()
            return None
        return view, save

    def remove_item(ch, iid):
        row, _owner = a.get_item(int(iid) if iid.isascii() and iid.isdigit() else 0)
        if row["owner_id"] != ch["id"]:
            abort(404)
        if hero_lock.locked(ch):
            hero_lock.ask(ch, [{"op": "delete", "iid": row["id"], "name": row["name"]}])
            return SENT
        snap = a.Snapshot().item(row["id"]).char(ch["id"])
        get_db().execute("DELETE FROM items WHERE id = ?", (row["id"],))
        a.item_log(ch, f"из инвентаря убрано «{row['name']}»", snap)
        a.save_char_state(ch["id"], a.load_char_state(ch["id"]))
        get_db().commit()

    def new_item(ch, _arg):
        eq = HB.seen_equipment()
        names = sorted({x["name"] for sec in ("weapons", "armor", "gear") for x in eq[sec]}, key=str.casefold)
        view = {"title": "Новая вещь", "note": "Название из справочника — вещь придёт со своими свойствами. Другое название — будет своя вещь героя."
                + (" Вещь появится, когда Мастер примет." if hero_lock.locked(ch) else ""),
                "fields": [{"id": "name", "label": "Название", "type": "list", "value": "", "limit": 100, "list": names}, _num("qty", "Количество", 1, 9999)]}

        def save(new):
            title = " ".join(new.get("name", "").split())[:100]
            if not title:
                return "Впишите название."
            from werkzeug.datastructures import MultiDict
            form = dict(I.catalog_form(title) or {"name": title, "kind": "gear"})
            n = _int(new.get("qty"), 9999)
            form["qty"] = str(1 if n is None else n)
            name, kind, qty, weight, data = I.clean_item(MultiDict(form))
            if data["srd"] in I.WEAPONS:
                data["proficient"] = I.proficient_with(data["srd"], ch["calc"])
            if hero_lock.locked(ch):
                hero_lock.ask(ch, [{"op": "add", "name": name, "kind": kind, "qty": qty, "weight": weight, "data": data}])
                return SENT
            db = get_db()
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                             (ch["id"], name, kind, qty, weight, json.dumps(data, ensure_ascii=False), sort, a.now())).lastrowid
            snap = a.Snapshot()
            snap._add(f"item:{iid}", None)          # отмена = удалить добавленную вещь
            a.item_log(ch, f"в инвентарь добавлено «{name}»" + (f" ×{qty}" if qty != 1 else ""), snap)
            db.commit()
            return None
        return view, save

    def numbers(ch, sec):
        title, part, note = NUMBERS.get(sec) or abort(404)
        bag = {"href": url_for("character_view", cid=ch["id"]) + "#inventory", "text": "Открыть вещи героя"}
        return {"title": title, "note": note, "fields": [], "links": [bag if sec == "attack" else edit_link(ch, part)]}, None

    kinds = {"story": story, "lang": lang, "own": own, "coins": coins, "skill": skill, "item": item, "new": new_item, "num": numbers}

    @app.route("/character/<int:cid>/print/edit", methods=["GET", "POST"])
    @a.login_required
    def print_edit(cid):
        ch = a.get_character(cid)
        if not a.can_edit(ch):
            abort(403)
        kind, _, arg = request.values.get("what", "").partition(":")
        if request.method == "POST" and kind in ("skip", "print"):
            skip(ch, arg, kind == "print")
            return jsonify(ok=True)
        if request.method == "POST" and kind == "remove":
            return jsonify(ok=True, note=remove_item(ch, arg))
        if kind not in kinds:
            abort(404)
        view, save = kinds[kind](ch, arg)
        if request.method == "GET":
            return jsonify(view)
        if not save:
            abort(400)
        ids = {f["id"] for f in view["fields"]}
        err = save({k: v.replace("\r\n", "\n") for k, v in request.form.items() if k in ids})
        if err in (SENT, BACK):
            return jsonify(ok=True, note=err)
        return (jsonify(ok=False, error=err), 400) if err else jsonify(ok=True)

    def skipped(ch):
        """Строки, снятые кнопкой «Не печатать», — чтобы вернуть их с самого листа."""
        return [{"id": r["id"], "name": r["name"]} for r in skill_rows(ch) if not r["on"] and not r["service"]]

    mod = sys.modules[__name__]
    mod.skipped = skipped
    a.print_edit_mod = mod
    return mod
