"""«Ваятель рун»: заклинания рун есть у героя, только пока предмет с рунами при нём.

Предмет выбирают после долгого отдыха (окно «Что дал отдых», rest_choices.py): на вещь ложится метка
data["daily"] = [{"k": "rune_shaper", "by": id героя, …}]. Вещь отдали, продали, убрали в сундук — заклинания рун уходят
из листа и окна действия, вернулась — снова на месте. Счётчики рун остаются: руна не забыта, ей не на чем держаться.

Пока окно ни разу не спросило о предмете (герой создан или черта взята после отдыха), заклинания работают без него.
"""
import json

from turntables import class_options

TAG, SET = "rune_shaper", "giant_rune"


def carried(db, chid):
    """Название вещи с рунами в сумке героя или ""."""
    for r in db.execute("SELECT name, data FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND data LIKE ?", (chid, f'%"{TAG}"%')):
        if any(isinstance(t, dict) and t.get("k") == TAG and t.get("by") == chid for t in json.loads(r["data"] or "{}").get("daily") or []):
            return r["name"]
    return ""


def asked(db, chid):
    """Окно отдыха уже предлагало выбрать предмет: с этого дня руны держатся на нём."""
    return bool(db.execute("SELECT 1 FROM rest_days WHERE character_id = ? AND data LIKE ? LIMIT 1", (chid, f'%"{TAG}"%')).fetchone())


def settle(db, chid, data, calc, compute):
    """Поправить расчёт героя chid: без предмета — без заклинаний рун. compute(data) — тот же расчёт с другими выборами."""
    if not (calc.get("chosen") or {}).get(SET):
        return
    name = carried(db, chid)
    if not name and not asked(db, chid):
        return
    if not name:
        bare = compute(dict(data, choices={k: v for k, v in (data.get("choices") or {}).items() if k != SET}))
        calc.update({k: bare[k] for k in ("spells", "race_spells", "race_spell", "classes") if k in bare})       # classes — мультикласс: списки каждого класса
    line = f"руны на предмете «{name}»" if name else "предмета с рунами при вас нет — заклинания рун недоступны"
    fid = next((f["id"] for f in calc.get("feats") or [] if any(p.get("set") == SET for p in (class_options.FEAT_RULES.get(f["id"]) or {}).get("picks") or [])), TAG)
    calc["feat_notes"] = {fid: [line]}
