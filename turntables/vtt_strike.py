"""Поле: нажал на врага — видно, чем ударить. Атаки действующего лица с листа или из статблока против выбранной фишки:
достаёт ли, преимущество или помеха, готовая ссылка в окно «Действие» с целью и оружием. Кости — настоящие, бросок — там же, где всегда.

  strike(m, c, at, tt, role, d) — {who, econ, rows: [{name, hit, dmg, dt, st, note, href}], stunts: [{name, href}], more} или None: действовать за at нельзя.
stunts — захват, толчок и включённые манёвры (turntables/stunts.py), вплотную и в свой ход.
Расстояние, укрытие и подсказки пары (d) уже посчитаны в vtt_tactic.aim; причины ▲▼ — те же, что в окне атаки (combat_plus.attack_setup).
"""
import json
import re

from flask import url_for

from turntables import combat_rules as CR
from turntables import feat_hints as FH


def spell_range(text):
    """«Касание» → 5, «60 фт.» → 60; «На себя», «Особая» — None."""
    if (text or "").startswith("Касание"):
        return 5
    m = re.match(r"(\d+) фт", text or "")
    return int(m[1]) if m else None


def install(a, K):
    def econ_of(cid, akey):
        """Чем бьют: в свой ход — действие (или следующая атака того же действия), в чужой — реакция, вне боя — ничего."""
        cb, row = a.combat_row_of(cid, akey)
        if row is None:
            return "", {}, False, {}
        econ = json.loads(row["econ"] or "{}")
        order = a.combat_order(cb["id"])
        now = {r["id"] for r in a.turn_group_at(cid, order, cb["turn"])} if order else set()
        if row["id"] not in now:
            return "reaction", {"econ": "reaction"}, bool(econ.get("reaction")), econ
        kw = a.attack_kw(cid, akey, econ)
        return "action", kw, "chain" not in kw and bool(econ.get("action")) and (not econ.get("surge") or bool(econ.get("action2"))), econ

    def weapons(cid, akey, tkey, d, mode):
        for s in a.attack_sources(akey, cid):
            if s["sel"].startswith("src-melee="):          # пинок, удар рогами и прочее — в самом окне
                continue
            near = CR.field_reach(s, False, d["ft"], d["reach"])
            far = s.get("thrown") and not near["ok"] and mode != "reaction"
            r = CR.field_reach(s, True, d["ft"], d["reach"]) if far else near
            if mode == "reaction" and (not s["melee"] or not r["ok"]):          # атака по возможности — рукопашная и вплотную
                continue
            full = a.attack_setup(cid, akey, tkey, s["sel"], thrown=bool(far))
            if full is None:
                continue
            src, on = full["src"], {x["side"] for x in full["reasons"] if x["on"]}
            if r["long"] and not any(x["id"] == "long" for x in full["reasons"]):          # «Меткий стрелок»: дальней дистанции нет
                r = dict(r, note="")
            yield {"name": ("Метнуть: " if far else "") + s["name"], "hit": CR.fmt(src["bonus"]), "dmg": src["dmg"] or "", "dt": src.get("dtype") or "",
                   "st": "no" if not r["ok"] else "adv" if on == {"adv"} else "dis" if on == {"dis"} else "ok", "note": r["note"], "kw": dict(ty="attack", pick=s["sel"], **({"thrown": 1} if far else {}))}

    def spells(cid, akey, d, mode):
        """Заклинания по одной цели: с броском атаки или со спасброском против урона. Области — инструментом «Область»."""
        opts = a.actor_options(akey, cid)
        calc = opts["ch"]["calc"] if opts.get("is_pc") else {}
        for sp in opts.get("spells") or [] if mode != "reaction" else []:
            n = a.spell_numbers_cast(sp["id"]) or {}
            far, t = spell_range(sp.get("range")), (sp.get("time") or "").lower()
            if not far or n.get("shape") or not n.get("dmg") or not (n.get("atk") or n.get("save")) or not ("бонусн" in t or t.startswith("1 действ")):
                continue
            if n.get("atk") and FH.has(calc, "spell_sniper"):
                far *= 2
            save = next((x["name"] for x in a.dnd_data.ABILITIES if x["id"] == n.get("save")), "")
            sa = opts.get("spell_attack") or {}
            yield {"name": sp["name"], "hit": str(sa.get("attack") or "") if n.get("atk") else "", "save": f"{save} Сл {sa.get('dc')}" if not n.get("atk") and sa.get("dc") else save if not n.get("atk") else "",
                   "lvl": sp["level"], "st": "ok" if d["ft"] <= far else "no", "note": "" if d["ft"] <= far else f"дальность {far} фт.",
                   "kw": dict(ty="spell", pick=f"src-spell={sp['id']}", **({"econ": "bonus"} if "бонусн" in t and mode else {}))}

    def strike(m, c, at, tt, role, d):
        cid, akey, tkey = c["id"], at["actor"], tt["actor"]
        if akey.split(":")[0] not in ("pc", "npc", "en") or tkey.split(":")[0] not in ("pc", "npc", "en") or not a.can_act_key(akey, c) \
                or a.combat_creature(akey, cid) is None or a.combat_creature(tkey, cid) is None:
            return None
        mode, kw, spent, econ = econ_of(cid, akey)
        back = url_for("campaign_map", cid=cid, f=m["id"])

        def href(**x):
            return url_for("action", cid=cid, actor=akey, t=tkey, next=back, **dict(kw, **x))
        rows = [dict(r, href=href(**r.pop("kw"))) for r in list(weapons(cid, akey, tkey, d, mode)) + list(spells(cid, akey, d, mode))]
        rows.sort(key=lambda r: (r["st"] == "no", "lvl" in r, r.get("lvl", 0)))
        stunts = [{"name": n, "href": href(ty="common", pick=f"src-common={k}", **({} if k in ("grapple", "shove") else {"econ": a.stunt_econ(k, econ), "chain": None}))}
                  for k, n in a.stunt_links(cid, akey, tkey, d["ft"], d["reach"])] if mode == "action" else []
        return {"who": K.token_name(at), "mode": mode, "spent": spent, "rows": rows, "stunts": stunts, "more": href()}

    K.strike = strike
