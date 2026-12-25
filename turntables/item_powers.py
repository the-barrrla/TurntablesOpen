"""Свойства магических вещей, которые срабатывают уже после удара. Сам удар — combat_rules.charge_addons, таблица — magic_items.CHARGE_HITS.

«Разрушающий цеп»: у метки на цели есть dot — «2к4 necrotic». Пока цель отравлена, в начале каждого её хода у Мастера появляется
карточка урона без спасброска (turntables/group_saves.py): выпавшее он вписывает рядом с «Применить». Отравление прошло — метка
уходит сама (on, turntables/marks.py).
«Ритуальный нож Ракдосов»: каждый убитый им прибавляет ножу заряд — душу (magic_items.KILL_CHARGE).

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/afflictions.py.
"""
import json

from turntables import combat_rules as CR
from turntables import magic_items as MI


def install(a):
    get_db = a.get_db
    a.affliction_tables = tuple(a.affliction_tables) + ("group_saves",)          # отмена хода убирает и карточку урона (restore_snapshot)
    prev_fire = a.fire_turn_event

    def fire_turn_event(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
        prev_fire(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes)
        turn_damage(who_row, when, chars, npc_names, snap, gm_notes)

    def turn_damage(who_row, when, chars, npc_names, snap, gm_notes):
        """Урон в начале (или в конце — «2к6 necrotic end») хода от меток с dot: каждой — своя карточка у Мастера."""
        row = get_db().execute("SELECT * FROM combatants WHERE id = ?", (who_row["id"],)).fetchone()          # состояние врага прежний шаг мог уже записать
        subj = a.combatant_subject(row, chars, npc_names, snap) if row else None
        if not subj or a.tracker.current_hp(subj[0], subj[1]) == 0:
            return
        cid = get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (row["combat_id"],)).fetchone()["campaign_id"]
        key = f"en:{row['id']}" if row["kind"] == "enemy" else f"{row['kind']}:{row['ref_id']}"
        for m in subj[0]["marks"]:
            dice, dt, at = ((m.get("dot") or "").split() + ["", "", ""])[:3]
            if not dice or (at or "start") != when:
                continue
            label = m["t"].partition(":")[0]
            gid, _ = a.group_save_create(cid, m.get("src", ""), m.get("src_name", ""), f"{label}: {'конец' if when == 'end' else 'начало'} хода", "con", 0, False, [], "", "", [key], True,
                                         nosave=True, need=[{"dice": dice, "dt": dt}])
            snap._add(f"row:group_saves:{gid}", None)
            gm_notes.append(f"{subj[1].name}: {label.lower()} — {dice} урона ({CR.DTYPE_RU[dt]}), впишите выпавшее.")

    a.fire_turn_event = fire_turn_event

    def kill_charge(cid, akey, atk, notes, snap):
        """Удар этим оружием убил: ещё один заряд, пока есть место."""
        iid = a.charge_src(cid, akey, atk).get("item")
        item = get_db().execute("SELECT * FROM items WHERE id = ?", (iid,)).fetchone() if iid else None
        d = json.loads(item["data"] or "{}") if item else {}
        said, n, top = MI.rule_of(d, MI.KILL_CHARGE), int(d.get("charges") or 0), int(d.get("charges_max") or 0)
        if not said or n >= top or d.get("unid") or d.get("attunement") and not d.get("attuned"):
            return
        snap.item(iid)
        get_db().execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(dict(d, charges=n + 1), ensure_ascii=False), iid))
        notes.append(f"«{item['name']}»: {said}, {n + 1} из {top}")

    a.kill_charge = kill_charge
