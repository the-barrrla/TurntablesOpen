"""Удар и взрыв («Ледяной кинжал»): атака бьёт одну цель, а взрыв — всех рядом, попала она или нет.

Числа взрыва — поле burst в turntables/spell_numbers_data.py: {"save", "dmg", "dt", "up", "ft"}, "half" — спасся, но половина. В окне «Действие» это отдельный
шаг после броска: кого задело и сколько выпало (static/action-win.js). Здесь из него получается просьба о спасброске
(turntables/group_saves.py) — урон от взрыва придёт после бросков, а крит удара на него не влияет.
"""
from turntables import combat_rules as CR, dnd_data as D, spell_numbers as SN


def dice(sid, slot=0):
    """Кости взрыва с учётом ячейки: «2к6», ячейка на круг выше — «3к6»."""
    b, lv = SN.burst_of(sid) or {}, (D.SPELLS_BY_ID.get(sid) or {}).get("level") or 0
    return SN.grow(b.get("dmg"), b.get("up"), slot - lv) if b.get("up") and lv and slot > lv else b.get("dmg") or ""


def install(a):
    def ask(cid, f, opts, actor_key, who, title, sid, slot, names, meta=None):
        """Спасброски от взрыва по полям boom, boom_t, boom_n: (id просьбы, строка для лога) или (None, "")."""
        b = SN.burst_of(sid)
        keys = [k for k in dict.fromkeys(f.getlist("boom_t")) if k in names] if b and f.get("boom") == "1" else []
        if not keys:
            return None, ""
        dt = f.get("mm_dt") if meta and "transmuted" in meta["keys"] and f.get("mm_dt") in CR.DTYPE_RU else b["dt"]
        n = max(0, min(999, CR.to_int(f.get("boom_n"), 0) or 0))
        dc = CR.to_int(f.get("gs_dc"), 0) or (opts.get("spell_attack") or {}).get("dc") or 10
        gid, text = a.group_save_create(cid, actor_key, who, f"{title}: взрыв", b["save"], max(1, min(40, dc)), bool(b.get("half")), [{"n": n, "dt": dt}] if n else [], CR.DTYPE_RU[dt], "",
                                        keys, True, spell=True, sp=sid, need=[] if n else [{"dice": dice(sid, slot), "dt": dt}],       # кости не вписаны — Мастер впишет их сам
                                        tweak=a.metamagic_tweak(meta))
        return gid, "взрыв, " + text

    a.spell_burst_ask = ask
